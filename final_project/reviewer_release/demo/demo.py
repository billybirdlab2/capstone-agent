#!/usr/bin/env python3
"""Offline ME295 reviewer commands. Python 3.9+, standard library."""
import argparse
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
from export_evidence import HERE, check, diagnostic, json_bytes, loads, policy, project, sha
from validate import release_files, runtime_cases, verify_data, verify_trace

ROOT = HERE.parent
sys.path.insert(0,str(ROOT))
from live_runner import safe_output_path


def read_checked(root):
    rebuilt = project(root / "evidence")
    stored = loads((root / "demo/data.json").read_bytes())
    check(stored == rebuilt, "The packaged browser projection differs from the source export")
    return rebuilt


def new_destination(raw_path):
    path = safe_output_path(raw_path)
    check(not path.is_relative_to(ROOT),"Choose a new output path outside the sealed release")
    if path.exists():
        raise FileExistsError("Output already exists: " + str(path))
    return path


def write_new(path, payload):
    path = new_destination(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False).encode()+b"\n")
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.link(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def rebuild(args):
    files = release_files(ROOT)
    evidence = args.evidence_dir.resolve()
    data = project(evidence)
    check(data == read_checked(ROOT), "Rebuild evidence differs from the pinned release")
    output = new_destination(args.out)
    output.parent.mkdir(parents=True,exist_ok=True)
    lock = output.with_name("." + output.name + ".build-lock")
    lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(dir=output.parent) as staging:
            tree=Path(staging)/"release"
            tree.mkdir()
            for name in [*files,Path("SHA256SUMS.txt")]:
                (tree/name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT/name, tree/name)
            (tree/"demo/data.json").write_bytes(json_bytes(data)+b"\n")
            # The HTML export is an offline primary deliverable. Rebuild it from its original assets.
            import subprocess
            subprocess.run([sys.executable, str(tree/"ui/build.py")], check=True, cwd=tree, stdout=sys.stderr)
            release_files(tree)
            verify_data(read_checked(tree))
            check(not output.exists() and not output.is_symlink(), "Build destination changed")
            os.rename(tree,output)
    finally:
        lock.rmdir()
    return {"release":str(output),"files_verified":len(files),"model_calls":0}


def grounding_rule(data):
    """Execute the actual conditional policy on the two previously observed C03 routes."""
    sys.path.insert(0,str(HERE/"vendor/engine"))
    import runner
    trace=data["traces"]["C03/conditional"]
    observations={}
    remaining=["dino", "sam"]
    budget=int(next(r["tool_cap"] for r in data["tables"]["index"] if r["stage"]=="fixed" and r["case"]=="C03" and r["policy"]=="conditional"))
    for event in trace["events"]:
        if event["event"] in {"initial","tool"}:
            route=event["route"]
            observations[route]=event["numeric_observation"]
            if route in remaining:
                remaining.remove(route)
        else:
            choices=runner.eligible_choices(observations, remaining, budget-(len(observations)-1), "spatial_summary", [])
            act,target,reason=runner.fixed("conditional",observations,choices,"spatial_summary")
            check({"action":act,"target":target,"reason":reason}==event["decision"],"Computed route differs from fixed trace")
    row=trace["evaluation"]
    return {"case":"C03","policy":"conditional","mode":"computed_now","model_calls":0,"selected":target,
            "inspected_count":observations[target]["count"],"archive_score_stage":row["stage"],
            "located":int(row["loc"]),"categorized":int(row["category"]),"reviewed":int(row["reviewed"]),
            "score_source":"Joined fixed-cohort independent reference counts. Raw geometry unavailable."}


def fixed_run(case_id, checked, output=None):
    cases=runtime_cases()
    check(case_id in cases,"Available check cases: " + ", ".join(sorted(cases)))
    case, data = cases[case_id]
    cohort="real" if case_id.startswith("R") else "synthetic"
    slot=dict(slot_id="F-"+case_id, arm="F",case_id=case_id,cohort=cohort)
    proto=checked["originalVerification"]["protocol_sha256"]
    if output is not None:
        trial=new_destination(output)
        policy.execute_trial(trial,slot,case,data,diagnostic,proto,mode="fixed")
        final, events=policy.verify_trial(trial,slot,case,data,diagnostic,proto,mode="fixed")
        observed=[r["tool"] for r in events if r["event"]=="feedback"]
    else:
        observed_data={}
        while True:
            _, action=policy._automatic("F",cohort,data["kind"],observed_data,0,diagnostic)
            if action["action"]!="inspect":
                break
            tool=action["target"]
            check(len(observed_data)<2 and tool not in observed_data,"Duplicate or overbudget fixed inspection")
            observed_data[tool]=diagnostic.dispatch(data,tool)
        check(action==policy._audited_terminal(data["kind"],observed_data),"Independent numeric checker disagrees")
        evidence_ids={tool:policy.digest(ob) for tool,ob in observed_data.items()}
        final={"diagnosis":action["target"],"evidence_digest":policy.digest(evidence_ids),
               "final_disposition":"DIAGNOSIS_SELECTED" if action["target"] else "NEEDS_HUMAN",
               "overall_gate_status":policy.gate_status(data)}
        observed=list(observed_data)
    row=next(r for r in checked["tables"]["baselines"] if r["case_id"]==case_id)
    check(final["evidence_digest"]==row["evidence_digest"] and (final["diagnosis"] or "")==row["diagnosis"] and
          (final["overall_gate_status"] or "")==row["overall_gate_status"],"Fresh deterministic reconstruction differs from archive")
    reference=next(f for f in checked["fixtures"] if f["id"]==case_id)
    complete=set(reference["required_tools"]) <= set(observed)
    supported=complete and (final["diagnosis"] or "needs_human")==reference["expected"]
    return {"case":case_id,"cohort":cohort,"mode":"computed_now","model_calls":0,"policy":"F",
            "diagnosis":final["diagnosis"],"disposition":final["final_disposition"],"gate":final["overall_gate_status"],
            "inspected":observed,"required_evidence_complete":complete,"supported":supported,
            "evidence_digest":final["evidence_digest"],"events_verified":len(events) if output is not None else None,"new_chain_verified":output is not None}


def run(args):
    if args.command=="build":
        return rebuild(args)
    if args.command=="test":
        suite=unittest.defaultTestLoader.discover(str(HERE / "tests"), pattern="test_*.py")
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        check(result.wasSuccessful(), "Acceptance tests failed")
        return {"tests":result.testsRun,"skipped":len(result.skipped),"success":True}
    if args.command=="live":
        from live_runner import run_live
        return run_live(args)
    if args.command=="verify":
        root=args.release.resolve()
        files=None if args.data_only else len(release_files(root))
        out=verify_data(read_checked(root))
        return dict(out, verified_manifest_files=files, new_model_calls=0)
    data=read_checked(ROOT)
    if args.command=="execute":
        from execute_trace import execute, execute_all
        result = execute_all(data) if args.all else execute(data,args.trace)
        if args.out:
            write_new(args.out,result)
        return result
    if args.command=="check":
        if args.case in {"C03","BOX-DEMO"} and args.out:
            raise ValueError("--out applies to sealed tracking checks")
        if args.case=="C03":
            return grounding_rule(data)
        if args.case=="BOX-DEMO":
            sys.path.insert(0,str(HERE/"vendor/geometry"))
            import score
            fixture=loads((HERE/"fixtures/boxes_synthetic.json").read_bytes())
            return {"mode":"synthetic","case":"BOX-DEMO","new_model_calls":0,
                    "score":score.score_boxes(fixture["predictions"],fixture["references"])}
        return fixed_run(args.case,data,args.out)
    key=args.trace or args.case+"/"+args.policy
    check(key in data["traces"],"No recorded excerpt for this selection. Available trace keys: "+", ".join(sorted(data["traces"])))
    trace=data["traces"][key]
    verify_trace(trace,runtime_cases())
    result={"mode":"recorded","model_calls_now":0,"export_verified":True,"trace":trace}
    if args.out:
        write_new(args.out,result)
        return {"wrote":str(args.out),"mode":"recorded","model_calls_now":0,"export_verified":True}
    return result


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    b=sub.add_parser("build",help="Rebuild the sealed offline release into a new external directory")
    b.add_argument("--evidence-dir",type=Path,default=ROOT/"evidence")
    b.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("verify",help="Check the release file manifest, data, trajectories, cohorts and fixtures")
    v.add_argument("--release",type=Path,default=ROOT)
    v.add_argument("--data-only",action="store_true",help="Development check before sealing a file manifest")
    r=sub.add_parser("replay",help="Replay the exported trace; zero model calls")
    r.add_argument("--case",default="C03")
    r.add_argument("--policy",default="iterative")
    r.add_argument("--trace",help="Exact trace key, e.g. T0001 or S002")
    r.add_argument("--out",type=Path,help="New JSON file; existing outputs are protected")
    e=sub.add_parser("execute",help="Re-execute diagnostic tools and scoring using recorded model decisions; zero model calls")
    g=e.add_mutually_exclusive_group()
    g.add_argument("--trace",default="R02/iterative")
    g.add_argument("--all",action="store_true")
    e.add_argument("--out",type=Path,help="New JSON receipt outside sealed release")
    c=sub.add_parser("check",help="Rerun the original deterministic policy or synthetic box matcher")
    c.add_argument("--case",default="R02")
    c.add_argument("--out",type=Path,help="Save a new sealed tracking trial outside the release. Default computes in memory.")
    c.add_argument("--policy",choices=["checklist"],default="checklist")
    sub.add_parser("test",help="Run offline acceptance tests; optional JS parity check requires Node")
    sys.path.insert(0,str(ROOT))
    from live_runner import add_live
    add_live(sub)
    return p


if __name__=="__main__":
    try:
        print(json.dumps(run(parser().parse_args()), indent=2, sort_keys=True, allow_nan=False))
    except (OSError, KeyError, ValueError, IndexError) as error:
        print("Stopped: "+str(error),file=sys.stderr)
        sys.exit(1)

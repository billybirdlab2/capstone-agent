#!/usr/bin/env python3
"""Run the frozen eight-case retrospective and optional N25 qualification diagnostic."""
import argparse
import csv
import hashlib
import html
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from n25_probe import inspect as inspect_n25
from historical.reanalyze_spatial import read_sources, CSV_SHA

HERE = Path(__file__).resolve().parent
ENGINE = HERE / "engine" / "runner.py"
ADAPTER = HERE / "engine" / "claude_adapter.py"
LAB3_SHA = "32ddab0dde01ffe787bb79c14fc092f34ee7c60c1785a1715a5c7e2ada504c76"
LAB3_ROOT = "Supporting_Materials/lab3_route_demo/"
CASES = [f"C{i:02d}" for i in range(1, 9)]
POLICIES = ["native", "sam", "dino", "conditional", "fixed1", "fixed2"]
N25_CASE = "C09"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def invoke(*args, quiet=False):
    return subprocess.run([sys.executable, str(ENGINE), *map(str, args)], text=True, capture_output=quiet, check=True)


def ref(runtime, name, packet):
    file = Path("artifacts") / (name + ".json")
    write(runtime/file, packet)
    return {"file":str(file),"sha256":sha((runtime/file).read_bytes())}


def prepare(args):
    work = args.work
    if sha(args.lab3.read_bytes()) != LAB3_SHA:
        raise ValueError("Expected the original Lab 3 Supporting_Materials_FINAL.zip in the runbook.")
    n25 = inspect_n25(args.n25) if args.n25 else None
    work.mkdir(parents=True, exist_ok=False)
    runtime = work/"runtime"
    (runtime/"artifacts").mkdir(parents=True)
    private = work/"offline_only"
    private.mkdir(mode=0o700)
    (work/"runs").mkdir()
    cases, groups, reference = [], {}, {}
    with ZipFile(args.lab3) as archive:
        public = json.loads(archive.read(LAB3_ROOT+"route_data/public/cases.json"))["cases"]
        for cid in CASES:
            rid = "R" + cid[1:]
            case = public[rid]
            if case["case"] != rid or case["split"] != "development":
                raise ValueError("Source case or split changed")
            group = groups.setdefault(case["scene"], "G%02d" % (len(groups)+1))
            routes = {}
            reference[cid] = {}
            for route in ("native", "sam", "dino"):
                raw = archive.read(f"{LAB3_ROOT}route_data/private/{rid}_{route}.json")
                row = json.loads(raw)
                shared = ("case", "scene", "split", "video_frame", "review_frame", "video_id")
                if any(row[k] != case[k] for k in shared) or row["action"] != route or row["coverage"] != "DONE":
                    raise ValueError("Archived lane identity/coverage changed")
                count = row["counts"]["predictions"]
                if type(count) is not int or count < 0 or (route == "native" and count != case["initial_native"]["emitted_boxes"]):
                    raise ValueError("Proposal count disagrees with source")
                packet = {"schema_version":1,"kind":"spatial_summary","route":route,"case_id":cid,
                          "source_sha256":sha(raw),"status":"available","prediction_count":count}
                routes[route] = ref(runtime, cid+"_"+route, packet)
                c = row["counts"]
                reference[cid][route] = {"reviewed":c["gold_objects"],"loc":c["tp"],"category":c["category_aware_tp"],
                    "predictions":count,"class_agree":c["matched_correct_category"],"sum_iou":row["sum_matched_box_iou"],
                    "artifact_sha256":routes[route]["sha256"],"original_record_sha256":sha(raw)}
            if len({r["reviewed"] for r in reference[cid].values()}) != 1:
                raise ValueError("Reviewed denominator differs by route")
            cases.append(dict(id=cid,kind="spatial_summary",group=group,split="dev",routes=routes))
    extra = []
    if args.extra_dev:
        if not args.upstream:
            raise ValueError("--extra-dev requires the original --upstream DYLAN_ALL_BRANCHES_BOX_SCORES.zip")
        frames, cohorts, _ = read_sources(args.upstream, args.lab3)
        pool = cohorts[1][1]
        # Stable scene-balanced round robin, without using policy outcomes to choose cases.
        queues = defaultdict(list)
        for alias, key in sorted(pool.items()):
            queues[key[0]].append((alias,key))
        chosen = []
        while len(chosen) < args.extra_dev:
            for scene in sorted(queues):
                if queues[scene] and len(chosen) < args.extra_dev:
                    chosen.append(queues[scene].pop(0))
        for alias, key in chosen:
            cid="C"+str(100+int(alias[1:]))
            group=groups.setdefault(key[0],"G%02d" % (len(groups)+1))
            routes={};reference[cid]={}
            for route,row in frames[key].items():
                count=int(row["predictions"])
                packet=dict(schema_version=1,kind="spatial_summary",route=route,case_id=cid,source_sha256=CSV_SHA,status="available",prediction_count=count)
                routes[route]=ref(runtime,cid+"_"+route,packet)
                reference[cid][route]=dict(reviewed=int(row["gold_objects"]),loc=int(row["tp"]),category=int(row["category_aware_tp"]),
                    predictions=count,artifact_sha256=routes[route]["sha256"],original_record_sha256=CSV_SHA)
            if len({r["reviewed"] for r in reference[cid].values()})!=1: raise ValueError("Inconsistent reviewed denominator")
            extra.append(cid)
            cases.append(dict(id=cid,kind="spatial_summary",group=group,split="dev",routes=routes))
    if n25:
        routes = {}
        for route in ("gate","remove","restart"):
            if route == "gate":
                statuses = [n25["gate_status"]]
                origin = n25["gate_receipt_sha256"]
            else:
                probes = [x for x in n25["probes"] if x["mode"]==route]
                statuses = [p["status"] for p in probes]
                origin = n25["restart_receipt_sha256"] if route == "restart" else n25["progress_receipt_sha256"]
            if not statuses or set(statuses)-{"PASS","FAIL","BLOCKED"}:
                raise ValueError("Unexpected historical qualification status")
            packet = dict(schema_version=1,kind="qualification",case_id=N25_CASE,route=route,
                          source_sha256=origin,status="available",checks_passed=statuses.count("PASS"),
                          checks_failed=statuses.count("FAIL"),checks_blocked=statuses.count("BLOCKED"))
            routes[route] = ref(runtime, N25_CASE+"_"+route, packet)
        cases.append(dict(id=N25_CASE,group="G09",split="retrospective",kind="qualification",routes=routes))
        write(private/"archive_qualification.json",n25)
    write(private/"archived_counts.json",reference)
    write(runtime/"cases.json",dict(schema_version=1,data_kind="research",cases=cases))
    invoke("freeze","--cases",runtime/"cases.json","--out",work/"experiment.lock.json","--model",args.model,"--adapter",ADAPTER)
    repeated = (("C01","C03","C04","C08",N25_CASE if n25 else "C07")
                if args.five_cases else ("C01","C03","C08"))
    schedule = {"fixed":[[c,p] for c in CASES for p in POLICIES],
                "smoke":[["C03","iterative"]],
                "paired":[[c,p] for c in CASES for p in ("single","iterative")],
                "reliability":[[c,"iterative"] for _ in range(args.repeats) for c in repeated]}
    if extra:
        schedule["extra-fixed"]=[[c,p] for c in extra for p in POLICIES]
        schedule["extra-paired"]=[[c,p] for c in extra for p in ("single","iterative")]
    if n25:
        schedule["fixed"] += [[N25_CASE,p] for p in ("fixed1","fixed2","fixed3")]
        schedule["diagnose"] = [[N25_CASE,"iterative"]]
    plan = {"first_three_cases":"C01, C03, C08 are fixed, previously inspected development frames.",
            "exposure":"All eight spatial cases previously inspected. N25 is a known, retrospective qualification failure.",
            "endpoints":"Paired localization/category support on independently archived counts. Report common-complete and all planned cases separately. Escalation emits no predictions. Missing trials remain missing.",
            "source_sha256":LAB3_SHA,"lock_sha256":sha((work/"experiment.lock.json").read_bytes()),
            "reference_sha256":sha((private/"archived_counts.json").read_bytes()),
            "driver_sha256":sha(Path(__file__).read_bytes()),"schedule":schedule,"model":args.model}
    write(work/"study-plan.json",plan)
    write(work/"study-seal.json",{"study_plan_sha256":sha((work/"study-plan.json").read_bytes())})
    print(f"Prepared {len(CASES)+len(extra)} spatial cases in {len(groups)} groups; qualification cases: {int(bool(n25))}.")
    print("Model pin:",args.model,". No model calls were made during preparation.")


def frozen(work):
    seal=read(work/"study-seal.json")
    if sha((work/"study-plan.json").read_bytes()) != seal["study_plan_sha256"]:
        raise ValueError("Study plan digest changed")
    plan = read(work/"study-plan.json")
    if (sha((work/"experiment.lock.json").read_bytes()) != plan["lock_sha256"]
            or sha(Path(__file__).read_bytes()) != plan["driver_sha256"]):
        raise ValueError("Frozen protocol or study driver changed")
    return plan


def runs(args):
    work=args.work
    plan=frozen(work)
    group=args.stage
    if group not in plan["schedule"]:
        raise ValueError("No such group in this study (N25 was optional at preparation).")
    if group not in ("fixed","extra-fixed") and not args.allow_fresh:
        raise ValueError("This group uses fresh provider calls. Supply --allow-fresh only after checking budget and disclosure.")
    dest=work/"runs"/group
    dest.mkdir(exist_ok=False)
    failures=0
    for i,(case,policy) in enumerate(plan["schedule"][group],1):
        out=dest/f"{i:03d}"
        cmd=["run","--lock",work/"experiment.lock.json","--case",case,"--policy",policy,"--out",out]
        if group not in ("fixed","extra-fixed"):
            cmd+=["--fresh"]
        try:
            invoke(*cmd,quiet=True)
            final=read(out/"final.json")
            print(f"{i:03d} {case} {policy} {final['outcome']} {final['stop_reason']}",flush=True)
            if group not in ("fixed","extra-fixed") and (not final.get("model_calls") or not final.get("valid_model_decisions",1)
                                   or any(token in final["stop_reason"].lower() for token in ("invalid","error","timeout","refusal","model_failure","provider"))):
                failures+=1
                if i==1:
                    print("First trial did not establish a usable fresh call. Remaining scheduled attempts are preserved as not run.")
                    break
        except (subprocess.CalledProcessError,FileNotFoundError,ValueError) as exc:
            failures+=1
            # Local only: retain bounded runner errors for troubleshooting.
            msg=(getattr(exc,"stderr",None) or str(exc))[-4000:]
            write(dest/f"{i:03d}_failure.json",dict(case=case,policy=policy,error=msg))
            print(f"{i:03d} {case} {policy} runner error; local failure receipt written.",flush=True)
            if i==1 and group not in ("fixed","extra-fixed"):
                print("Stopping fresh calls after the first setup failure.")
                break
    return int(bool(failures))


def export_csv(path, rows, keys):
    with path.open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=keys,extrasaction="ignore");w.writeheader();w.writerows(rows)


def report(args):
    w=args.work
    plan=frozen(w)
    if sha((w/"offline_only/archived_counts.json").read_bytes()) != plan["reference_sha256"]:
        raise ValueError("Evaluator archive changed")
    lookup=read(w/"offline_only/archived_counts.json")
    cases={c["id"]:c for c in read(w/"runtime/cases.json")["cases"]}
    target=args.out
    target.mkdir(parents=True,exist_ok=False)
    rows=[]
    # Every scheduled case is accounted for, including stages that were never started.
    usage_rows=[]
    for group,design in plan["schedule"].items():
        for i,(cid,policy) in enumerate(design,1):
            path=w/"runs"/group/f"{i:03d}"
            den=lookup[cid]["native"]["reviewed"] if cid in lookup else None
            row=dict(stage=group,trial=i,case=cid,scene=cases[cid]["group"],policy=policy,status="NOT_RUN",
                     route="",outcome="",reason="",loc=None,category=None,reviewed=den,predictions=None,
                     model_calls=None,tool_calls=None,valid_model_decisions=None,tool_feedback_followed_by_valid_fresh_decision=None,sha256="",scope=cases[cid]["kind"])
            if (path/"final.json").exists():
                invoke("audit","--run",path,quiet=True)
                f=read(path/"final.json")
                if f["case_id"]!=cid or f["policy"]!=policy or f["protocol_sha256"]!=plan["lock_sha256"]:
                    raise ValueError("Final record does not match locked plan")
                row.update(status="SEALED",route=f["selected_route"] or "",outcome=f["outcome"],reason=f["stop_reason"],
                           tool_calls=f["tool_calls"],model_calls=f["model_calls"],sha256=sha((path/"final.json").read_bytes()))
                events=[json.loads(line) for line in (path/"steps.jsonl").read_text().splitlines()]
                fresh_decisions=[e for e in events if e["event"]=="decision" and e.get("model_decision")]
                errors=[e for e in events if e["event"] in ("error","tool_error") or (e["event"]=="decision" and not e.get("valid"))]
                row["status"]="SEALED_TECHNICAL_FAILURE" if errors else "SEALED"
                for e in fresh_decisions:
                    receipt=e["model_receipt"]; u=receipt.get("usage",{})
                    usage_rows.append(dict(stage=group,trial=i,case=cid,policy=policy,step=e["seq"],valid=e["valid"],
                        model_reported=receipt.get("model"),latency_s=receipt.get("latency_s"),input_tokens=u.get("input_tokens"),
                        output_tokens=u.get("output_tokens"),cost_usd_cli=u.get("cost_usd"),error=receipt.get("error")))
                row["valid_model_decisions"]=sum(e["valid"] for e in fresh_decisions)
                row["tool_feedback_followed_by_valid_fresh_decision"]=any(e["event"]=="tool" and any(
                    later.get("event")=="decision" and later.get("model_decision") and later.get("valid") for later in events[j+1:])
                    for j,e in enumerate(events))
                if errors: pass
                elif cid in lookup and row["outcome"]=="SELECTED":
                    s=lookup[cid][row["route"]]
                    if f["selected_artifact_sha256"]!=s["artifact_sha256"]:
                        raise ValueError("Outcome is bound to a different archived artifact")
                    row.update(loc=s["loc"],category=s["category"],predictions=s["predictions"])
                elif cid in lookup and row["outcome"]=="NEEDS_HUMAN":
                    row.update(loc=0,category=0,predictions=0)
            elif path.exists() or (path.parent/f"{i:03d}_failure.json").exists():
                row["status"]="INCOMPLETE_OR_ERROR"
            rows.append(row)
    export_csv(target/"results_by_case.csv",rows,rows[0].keys())
    aggregate=[]
    for stage,policy,scope in sorted({(r["stage"],r["policy"],r["scope"]) for r in rows}):
        cohort=[r for r in rows if (r["stage"],r["policy"],r["scope"])==(stage,policy,scope)]
        done=[r for r in cohort if r["status"].startswith("SEALED")]
        scored=[r for r in done if r["loc"] is not None]
        aggregate.append(dict(stage=stage,policy=policy,scope=scope,scheduled=len(cohort),sealed=len(done),
                         scored=len(scored),technical_failures=sum(r["status"]=="SEALED_TECHNICAL_FAILURE" for r in done),needs_human=sum(r["outcome"]=="NEEDS_HUMAN" for r in done),
                         planned_reviewed=sum(r["reviewed"] for r in cohort) if cohort[0]["reviewed"] is not None else None,
                         scored_reviewed=sum(r["reviewed"] for r in scored) if scored else None,
                         loc=sum(r["loc"] for r in scored) if scored else None,category=sum(r["category"] for r in scored) if scored else None,
                         predictions=sum(r["predictions"] for r in scored) if scored else None,
                         tool_calls=sum(r["tool_calls"] for r in done) if done else None,
                         model_calls=sum(r["model_calls"] for r in done) if done else None))
    export_csv(target/"results_by_policy.csv",aggregate,aggregate[0].keys())
    fields=["case","scene","left_policy","right_policy","left_status","right_status","reviewed","loc_delta","category_delta","left_calls","right_calls"]
    pairs=[]
    for cid in [c for c in cases if c in lookup]:
        fresh_stage, fixed_stage = ("paired","fixed") if cid in CASES else ("extra-paired","extra-fixed")
        left=next(r for r in rows if r["stage"]==fresh_stage and r["case"]==cid and r["policy"]=="iterative")
        for baseline in ("conditional","fixed2","single"):
            right=next(r for r in rows if r["stage"]==(fresh_stage if baseline=="single" else fixed_stage) and r["case"]==cid and r["policy"]==baseline)
            paired=left["loc"] is not None and right["loc"] is not None
            pairs.append(dict(case=cid,scene=left["scene"],left_policy="iterative",right_policy=baseline,left_status=left["status"],right_status=right["status"],
                              reviewed=left["reviewed"],loc_delta=left["loc"]-right["loc"] if paired else None,
                              category_delta=left["category"]-right["category"] if paired else None,left_calls=left["tool_calls"],right_calls=right["tool_calls"]))
    export_csv(target/"paired_differences.csv",pairs,fields)
    export_csv(target/"reliability_trials.csv",[r for r in rows if r["stage"]=="reliability"],rows[0].keys())
    export_csv(target/"failure_cases.csv",[r for r in rows if r["status"]!="SEALED" or r["outcome"]=="NEEDS_HUMAN"],rows[0].keys())
    export_csv(target/"resource_usage.csv",usage_rows,["stage","trial","case","policy","step","valid","model_reported","latency_s","input_tokens","output_tokens","cost_usd_cli","error"])
    trace=[]
    for r in rows:
        if not r["status"].startswith("SEALED") or (r["stage"] in ("fixed","extra-fixed") and r["policy"] not in ("conditional","fixed2")):continue
        path=w/"runs"/r["stage"]/f"{r['trial']:03d}"
        # Numeric result tables are shareable only after owner review. The viewer is private.
        steps=(path/"steps.jsonl").read_text(encoding="utf-8")
        trace.append("<details><summary>"+html.escape(f"{r['stage']} / {r['case']} / {r['policy']} / {r['outcome']}")+"</summary><p>Decision and tool receipts</p><pre>"+html.escape(steps)+"</pre><p>Sealed output</p><pre>"+html.escape(json.dumps(read(path/"final.json"),indent=2))+"</pre><p>Separate archived outcome: "+html.escape(str((r["loc"],r["category"],r["reviewed"])))+"</p></details>")
    (target/"DEMO_PRIVATE.html").write_text('<!doctype html><html><meta charset="utf-8"><title>Lab 4 evidence viewer</title><style>body{max-width:68rem;margin:3rem auto;font:16px system-ui}details{padding:.7rem;border-top:1px solid #ccc}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f4f6f8;padding:1rem}</style><h1>Lab 4 evidence viewer</h1><p>Local review only. Open a trial to inspect its selected evidence and independently stored outcome. Qualification cases have no spatial score.</p>'+''.join(trace)+'</html>',encoding='utf-8')
    write(target/"run_summary.json",dict(protocol_sha256=plan["lock_sha256"],source_sha256=LAB3_SHA,
          observed_statuses=dict(Counter(r["status"] for r in rows)),fresh_sealed=sum(r["status"]=="SEALED" and r["stage"] not in ("fixed","extra-fixed") for r in rows),
          unit="Precomputed one-to-one matches to partial reviewed Gold, IoU ≥ 0.5; raw geometry unavailable for this eight-case archive.",
          temporal="C09, if present, is one retrospective N25 v1.11 qualification diagnostic; no temporal accuracy measured."))
    print("Wrote local evidence tables and viewer:",target)
    print("For sharing, start with run_summary.json, results_by_policy.csv, paired_differences.csv, and results_by_case.csv after review.")


def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("prepare");a.add_argument("--work",type=Path,required=True);a.add_argument("--lab3",type=Path,required=True)
    a.add_argument("--n25",type=Path);a.add_argument("--upstream",type=Path);a.add_argument("--extra-dev",type=int,choices=(0,6,31),default=0);a.add_argument("--model",default="claude-opus-5-5")
    a.add_argument("--five-cases",action="store_true",help="Predeclare five reliability cases instead of three")
    a.add_argument("--repeats",type=int,choices=(3,5),default=3,help="Number of trials on each of three preselected development cases")
    a=sub.add_parser("run");a.add_argument("stage",choices=("fixed","extra-fixed","extra-paired","smoke","diagnose","paired","reliability"));a.add_argument("--allow-fresh",action="store_true");a.add_argument("--work",type=Path,required=True)
    a=sub.add_parser("report");a.add_argument("--work",type=Path,required=True);a.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if args.cmd=="prepare": prepare(args)
    elif args.cmd=="run": return runs(args)
    else: report(args)
    return 0


if __name__=="__main__":
    try: sys.exit(main())
    except (ValueError,OSError,subprocess.CalledProcessError,KeyError) as e:
        sys.exit(str(e))

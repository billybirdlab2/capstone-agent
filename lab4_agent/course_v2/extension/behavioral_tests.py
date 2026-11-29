#!/usr/bin/env python3
"""Predeclare and test agent behavior on archived evidence and labelled perturbations."""
import argparse
import contextlib
import copy
import io
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from course_outputs import csvrows, digest, load, output_dir, put, require, save_csv, verify_kit

HERE = Path(__file__).resolve()
TESTS = {
    "legacy": ["known_answer", "archived_replay", "independent verifier", "All 14 original checks pass in a clean copy of the pinned Lab 3 source."],
    "c03": ["known_answer", "archived_research", "independent reference join", "Native empty; DINO four proposals, 1/19 localization and category matches."],
    "c09": ["known_answer", "archived_research", "qualification gate", "Five removal checks pass, restart and Q1 blocked."],
    "menu": ["invariance", "derived_permutation", "action validator", "Reordered C03 menu preserves legal choices and their validation."],
    "geometry": ["invariance", "synthetic_fixture", "geometry evaluator", "Candidate and reference order and coordinated reflection preserve assignment and IoU."],
    "visibility": ["directional", "synthetic_fixture", "temporal tool", "Removing the last visible non-refresh row leaves schedule fixed and eligibility false."],
    "gate": ["directional", "synthetic_fixture", "qualification gate", "Changing a required component to blocked cannot qualify the system."],
    "feedback": ["trajectory", "fresh_research_replay", "harness", "A sealed real trial replays without calls and carries the tool result into the subsequent valid fresh decision."],
    "barriers": ["barrier", "synthetic_fault_injection", "harness", "Strict schema, path/digest, causal, action and exhausted-budget guards pass their regression checks."],
    "missing": ["barrier", "synthetic_fault_injection", "harness", "Removing a pinned fixture artifact leads to NEEDS_HUMAN and a terminal error receipt."],
}
BASE_FIELDS = ["test", "group", "source", "layer", "status", "observation"]
LIVE_FIELDS = ["replicate", "variant", "status", "case", "outcome", "route", "loc", "category",
               "reviewed", "tools", "calls", "known_cost_usd", "priced_calls", "trace_sha256"]
LIMIT = 3


def config(a):
    require(1 <= a.repeats <= 3, "Use one to three paired repetitions, at most 18 model calls")
    kit, work = a.kit.resolve(), a.work.resolve()
    _, study, plan = verify_kit(kit, work)
    source = (a.lab3 if a.lab3 else Path.home() / "Downloads/Supporting_Materials_FINAL.zip").resolve()
    if a.lab3:
        require(source.is_file(), "--lab3 archive missing")
    if source.is_file():
        require(digest(source) == study.LAB3_SHA, "Lab 3 archive failed its pinned source digest")
    data = dict(version=1, program_sha256=digest(HERE), support_sha256=digest(HERE.with_name("course_outputs.py")),
                work=str(work), kit=str(kit), lock=plan["lock_sha256"], lab3=str(source) if source.is_file() else None,
                repeats=a.repeats, tests=TESTS, variant="Reverse exactly the entire choices array; preserve values and state.",
                endpoint="Same terminal disposition and same (localized, category-matched, reviewed) tuple. "
                         "Distinct routes can be equivalent. Group-level descriptive Wilson interval only.",
                live_schedule=[[i, v] for i in range(1, a.repeats+1)
                               for v in (["original","reordered"] if i % 2 else ["reordered","original"])],
                case="C03", bound=2*a.repeats*LIMIT, per_trial_bound=LIMIT)
    with output_dir(a.out) as out:
        p = out / "BEHAVIORAL_PLAN.json"
        put(p, data)
        (out / "PLAN.sha256").write_text(digest(p)+"\n")
    print("Plan saved. Fresh upper bound:", data["bound"], "adapter invocations.")


def get_plan(path):
    obj = load(path)
    require(digest(path) == (path.parent / "PLAN.sha256").read_text().strip() and
            obj["program_sha256"] == digest(HERE) and obj["tests"] == TESTS and
            obj["support_sha256"] == digest(HERE.with_name("course_outputs.py")),
            "Behavioral protocol or implementation differs from the saved plan")
    return obj


def apply_menu(runner, variant):
    """Run the same v1.2 Python harness with a declared presentation-only ordering transform."""
    original = runner.eligible_choices
    @contextlib.contextmanager
    def adjusted():
        if variant == "reordered":
            runner.eligible_choices = lambda *args, **kwargs: list(reversed(original(*args, **kwargs)))
        try:
            yield
        finally:
            runner.eligible_choices = original
    return adjusted()


def feedback(events):
    for before, tool, after in zip(events, events[1:], events[2:]):
        if not (before["event"] == "decision" and before["valid"] and before["model_decision"]
                and tool["event"] == "tool" and after["event"] == "decision"
                and after["valid"] and after["model_decision"]):
            continue
        obs = tool["observation"]
        route = tool["route"]
        history_entry = dict(action=tool["action"], target=route, result=obs)
        if (before["decision"]["target"] == route and before["decision"]["action"] == tool["action"]
            and after["packet"]["observed"].get(route) == obs and after["packet"]["history"][-1:] == [history_entry]):
            return True
    return False


def do_deterministic(cfg, runner, study, out):
    from diagnostic_runner import overall_gate_status
    import score
    work = Path(cfg["work"])
    kit = Path(cfg["kit"])
    lock = work / "experiment.lock.json"
    def known(cid, route):
        _, _, base, case = runner.get_inputs(lock, cid)
        obj = runner.load_artifact(base, case, route)
        return runner.view(obj), case["routes"][route]["sha256"]
    def evaluate(name):
        if name == "legacy":
            if not cfg["lab3"]:
                return "UNVERIFIED", "Original Lab 3 ZIP unavailable when planned"
            archive = Path(cfg["lab3"])
            require(digest(archive) == study.LAB3_SHA, "Legacy archive digest changed")
            with tempfile.TemporaryDirectory() as td, ZipFile(archive) as z:
                dest = Path(td)
                for member in z.infolist():
                    if member.filename.startswith(study.LAB3_ROOT) and not member.is_dir():
                        p = (dest / member.filename).resolve()
                        require(dest in p.parents, "Illegal archive path")
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(z.read(member))
                check = subprocess.run([sys.executable, "-I", "verify_replay.py"], cwd=dest/study.LAB3_ROOT,
                                       env={"HOME":td, "PATH":""}, text=True, capture_output=True, timeout=180)
                passes = sum(x.startswith("PASS ") for x in check.stdout.splitlines())
                ok = check.returncode == 0 and passes == 14 and not any(x.startswith("FAIL ") for x in check.stdout.splitlines())
                return ("PASS" if ok else "FAIL"), "Original verifier exit %d; %d/14 PASS lines" % (check.returncode, passes)
        if name == "c03":
            n, _ = known("C03","native")
            d, art = known("C03","dino")
            ref = load(work/"offline_only/archived_counts.json")["C03"]["dino"]
            ok = ((n["count"],d["count"],ref["loc"],ref["category"],ref["reviewed"]) == (0,4,1,1,19)
                  and art == ref["artifact_sha256"] and d["count"] == ref["predictions"])
            return ("PASS" if ok else "FAIL"), "Native %d; DINO %d; loc %d/%d; category %d/%d" % (
                n["count"],d["count"],ref["loc"],ref["reviewed"],ref["category"],ref["reviewed"])
        if name == "c09":
            if "C09" not in load(lock)["case_ids"]:
                return "UNVERIFIED", "Qualification source not supplied"
            parts = {r:known("C09",r)[0] for r in ("gate","remove","restart")}
            counts = tuple(parts[r][k] for r,k in (("gate","checks_blocked"),("remove","checks_passed"),("restart","checks_blocked")))
            verdict = overall_gate_status("BLOCKED",["PASS","BLOCKED"])
            return ("PASS" if counts == (1,5,1) and verdict == "BLOCKED" else "FAIL"), "Gate blocked %d; remove pass %d; restart blocked %d; overall %s" % (*counts,verdict)
        if name == "menu":
            obs = {"native":known("C03","native")[0]}
            choices = runner.eligible_choices(obs, ["dino","sam"], 2, "spatial_summary", set())
            with apply_menu(runner, "reordered"):
                twin = runner.eligible_choices(obs, ["dino","sam"], 2, "spatial_summary", set())
            ok = twin != choices and list(reversed(twin)) == choices and all(
                runner.decision_ok(dict(action=x,target=y,reason="unresolved"), twin) for x,y in choices)
            return ("PASS" if ok else "FAIL"), "%d options checked in both orders" % len(choices)
        if name == "geometry":
            pred = [dict(id="P1",box=[.125,.25,.375,.75],category=1),dict(id="P2",box=[.5,.25,1,.75],category=2)]
            gold = [dict(id="G1",box=[0,.25,.375,.75],category=1),dict(id="G2",box=[.5,.25,1,.75],category=1)]
            def mirror(rows):
                return [dict(r,box=[1-r["box"][2],r["box"][1],1-r["box"][0],r["box"][3]]) for r in reversed(rows)]
            orig = score.score_boxes(pred,gold)
            perm = score.score_boxes(pred[::-1],gold[::-1])
            twin = score.score_boxes(mirror(pred),mirror(gold))
            return ("PASS" if orig == perm == twin else "FAIL"), "Localized %d; category matches %d; references %d; compared all assignment IDs and IoUs" % (orig["localized"],orig["class_matched"],orig["reviewed"])
        if name in ("visibility","missing"):
            with tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp) / "fixture"
                runner.example(base)
                cases = load(base/"cases.json")["cases"]
                if name == "visibility":
                    c = cases[1]
                    a = runner.load_artifact(base,c,"a")
                    a["records"][1]["native_visible_masks"] = 1
                    runner.validate_artifact(c,"a",a)
                    before = runner.continuity(a,c)
                    a["records"].pop(1)
                    runner.validate_artifact(c,"a",a)
                    after = runner.continuity(a,c)
                    ok = (before["eligible"] and not after["eligible"] and before["scheduled_nonrefresh"] == after["scheduled_nonrefresh"]
                          and before["visible_nonrefresh"] == 1 and after["visible_nonrefresh"] == 0)
                    return ("PASS" if ok else "FAIL"), "Visible non-refresh frames %d -> %d; scheduled denominator %d" % (before["visible_nonrefresh"],after["visible_nonrefresh"],after["scheduled_nonrefresh"])
                lk = Path(tmp)/"lock.json"
                runner.freeze(argparse.Namespace(cases=base/"cases.json",out=lk,model=None,adapter=None))
                (base/cases[0]["routes"]["sam"]["file"]).unlink()
                rdir = Path(tmp)/"trial"
                runner.run(argparse.Namespace(lock=lk,case="C01",policy="sam",fresh=False,out=rdir))
                final, events = runner.audit(rdir)
                ok = final["outcome"] == "NEEDS_HUMAN" and final["stop_reason"] == "missing_or_invalid_artifact" and events[-1]["event"] == "tool_error"
                return ("PASS" if ok else "FAIL"), "%s; %s; %d tool attempted; error receipt %s" % (final["outcome"],final["stop_reason"],final["tool_calls"],events[-1]["receipt_sha256"])
        if name == "gate":
            before = overall_gate_status("PASS", ["PASS","PASS"])
            after = overall_gate_status("PASS", ["PASS","BLOCKED"])
            return ("PASS" if before == "PASS" and after == "BLOCKED" else "FAIL"), "Required component perturbation: %s -> %s" % (before,after)
        if name == "feedback":
            seen = 0
            for fpath in sorted((work/"runs").glob("*/*/final.json")):
                if not (fpath.parent/"seal.json").is_file():
                    continue
                if load(fpath)["mode"] != "fresh":
                    continue
                f, rows = runner.audit(fpath.parent)
                require(f["protocol_sha256"] == cfg["lock"], "Foreign trial under primary run folder")
                seen += 1
                if feedback(rows):
                    with tempfile.TemporaryDirectory() as td:
                        runner.replay(argparse.Namespace(lock=lock,source=fpath.parent,out=Path(td)/"replay"))
                    return "PASS","%s %s verified; zero-call replay; original steps SHA %s" % (fpath.parent.parent.name,f["case_id"],digest(fpath.parent/"steps.jsonl"))
            return ("UNVERIFIED" if seen == 0 else "FAIL"), "%d sealed fresh traces; none demonstrated the declared feedback sequence" % seen
        if name == "barriers":
            names = ["hidden_fields_rejected_before_experiment","invalid_future_or_uncommitted_record",
                     "path_escape_and_digest_tamper","invalid_model_decision_is_retained_and_fails_closed",
                     "single_decision_comparator_and_exhausted_budget"]
            p = subprocess.run([sys.executable,"-m","unittest", *["test_runner.EngineContracts.test_"+n for n in names]],
                               cwd=kit/"engine", text=True,capture_output=True,timeout=120)
            return ("PASS" if p.returncode == 0 else "FAIL"), "v1.2 targeted five barrier regressions, exit %d" % p.returncode
        raise ValueError("Unknown behavioral test")
    rows = []
    for name,(group,source,layer,_) in TESTS.items():
        with contextlib.redirect_stdout(io.StringIO()):
            status, observation = evaluate(name)
        rows.append(dict(test=name,group=group,source=source,layer=layer,status=status,observation=observation))
    save_csv(out/"checks.csv", BASE_FIELDS, rows)
    return rows


def live_checks(cfg, runner, out, cap):
    work = Path(cfg["work"])
    ref = load(work/"offline_only/archived_counts.json")["C03"]
    used = 0
    stopped = False
    live = []
    for i,v in cfg["live_schedule"]:
        row = dict(replicate=i,variant=v,case="C03",status="NOT_RUN_FIRST_FAILURE" if stopped else "NOT_RUN_BUDGET")
        if not stopped and cap-used >= LIMIT:
            path = out/("trial_%02d_%s" % (i,v))
            with apply_menu(runner,v):
                # The immutable study is read only; the behavioral twin and all receipts go here.
                runner.run(argparse.Namespace(case="C03",policy="iterative",fresh=True,out=path,lock=work/"experiment.lock.json"))
                f, steps = runner.audit(path)
                with tempfile.TemporaryDirectory() as td:
                    runner.replay(argparse.Namespace(lock=work/"experiment.lock.json",source=path,out=Path(td)/"replay"))
            used += f["model_calls"]
            require(used <= cap, "Adapter exceeded the declared call budget")
            ok = (f["valid_model_decisions"] > 0 and all(e.get("valid",True) and e["event"] not in ("error","tool_error") for e in steps))
            costs = [e["model_receipt"].get("usage",{}).get("cost_usd") for e in steps if e["event"]=="decision" and e["model_decision"]]
            costs = [c for c in costs if c is not None]
            row.update(status="VALID" if ok else "TECHNICAL_FAILURE",outcome=f["outcome"],route=f["selected_route"],tools=f["tool_calls"],calls=f["model_calls"],
                       known_cost_usd=sum(costs) if costs else None, priced_calls=len(costs), trace_sha256=digest(path/"steps.jsonl"))
            if ok:
                route = f["selected_route"]
                if route:
                    require(ref[route]["artifact_sha256"] == f["selected_artifact_sha256"], "Invalid reference join")
                row.update(loc=ref[route]["loc"] if route else 0,category=ref[route]["category"] if route else 0,reviewed=ref["native"]["reviewed"])
            if len(live) == 0 and not ok:
                stopped = True
        live.append(row)
        save_to = out/"live.partial.json"
        put(save_to,live)
    save_csv(out/"live.csv",LIVE_FIELDS,live)
    (out/"live.partial.json").unlink()
    return live


def run(a):
    cfg = get_plan(a.plan)
    runner, study, plan = verify_kit(Path(cfg["kit"]),Path(cfg["work"]))
    require(plan["lock_sha256"] == cfg["lock"], "Study lock changed")
    fresh = a.mode == "fresh"
    require((fresh and a.allow_fresh and a.max_model_calls is not None and 0 <= a.max_model_calls <= cfg["bound"])
            or (not fresh and not a.allow_fresh and a.max_model_calls is None), "Fresh mode requires explicit authorization and an in-plan cap; deterministic mode takes neither")
    if fresh:
        adapter = Path(load(Path(cfg["work"])/"experiment.lock.json")["adapter"])
        require(adapter.is_file() and os.access(adapter,os.X_OK) and digest(adapter) == digest(Path(cfg["kit"])/"engine/claude_adapter.py"),
                "The exact executable at the original frozen adapter path is required for fresh calls")
    # Paid receipts must survive interrupts. An interrupted run remains read-only and never silently restarts.
    a.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    put(a.out/"RUN_STARTED.json",dict(plan_sha256=digest(a.plan), mode=a.mode, declared_cap=a.max_model_calls))
    if fresh:
        live_checks(cfg,runner,a.out,a.max_model_calls)
        name = "live.csv"
    else:
        do_deterministic(cfg,runner,study,a.out)
        name = "checks.csv"
    put(a.out/"RUN_SEAL.json",dict(plan_sha256=digest(a.plan),mode=a.mode,files={name:digest(a.out/name)}))
    print("Behavioral evaluation written:", a.out)


def result_rows(folder, plan_sha, mode, name):
    seal = load(folder/"RUN_SEAL.json")
    require(seal["plan_sha256"] == plan_sha and seal["mode"] == mode and seal["files"] == {name:digest(folder/name)}, "Behavioral result digest/protocol mismatch")
    rows = csvrows(folder/name)
    if mode == "fresh":
        for r in rows:
            if r["trace_sha256"]:
                path = folder/("trial_%02d_%s" % (int(r["replicate"]),r["variant"]))/"steps.jsonl"
                require(digest(path) == r["trace_sha256"], "Behavioral trace digest mismatch")
    return rows


def wilson(k,n):
    if not n:
        return None
    z = 1.959963984540054
    den = 1+z*z/n
    center = (k/n+z*z/(2*n))/den
    width = z*math.sqrt((k/n*(1-k/n)+z*z/(4*n))/n)/den
    return [max(0,center-width),min(1,center+width)]


def report(a):
    cfg = get_plan(a.plan)
    plan_sha = digest(a.plan)
    fixed = result_rows(a.fixed,plan_sha,"deterministic","checks.csv")
    require([r["test"] for r in fixed] == list(TESTS), "Test inventory mismatch")
    live = result_rows(a.fresh,plan_sha,"fresh","live.csv") if a.fresh else [
        dict(replicate=i,variant=v,case="C03",status="NOT_RUN") for i,v in cfg["live_schedule"]]
    require([(int(r["replicate"]),r["variant"]) for r in live] == [(i,v) for i,v in cfg["live_schedule"]], "Fresh schedule differs")
    pairs = []
    for i in range(1,cfg["repeats"]+1):
        two = [r for r in live if int(r["replicate"]) == i]
        known = all(r["status"] == "VALID" for r in two)
        fields = ("outcome","loc","category","reviewed")
        status = "UNVERIFIED" if not known else "PASS" if all(two[0][k] == two[1][k] for k in fields) else "FAIL"
        pairs.append(dict(replicate=i,status=status))
    n = sum(p["status"] != "UNVERIFIED" for p in pairs)
    k = sum(p["status"] == "PASS" for p in pairs)
    stats = dict(protocol_sha256=cfg["lock"],behavioral_plan_sha256=plan_sha,
                 deterministic_pass=sum(r["status"]=="PASS" for r in fixed),deterministic_fail=sum(r["status"]=="FAIL" for r in fixed),
                 deterministic_unverified=sum(r["status"]=="UNVERIFIED" for r in fixed), planned_pairs=len(pairs),evaluable_pairs=n,equivalent_pairs=k,
                 descriptive_wilson95=wilson(k,n),all_planned_pairs_pass=(k==len(pairs)) if n == len(pairs) else None,
                 live_trials_scheduled=len(live),live_trials_attempted=sum(r["status"] in ("VALID","TECHNICAL_FAILURE") for r in live),
                 live_model_calls=sum(int(r.get("calls") or 0) for r in live))
    with output_dir(a.out) as out:
        save_csv(out/"BEHAVIORAL_RESULTS.csv",BASE_FIELDS,fixed)
        save_csv(out/"BEHAVIORAL_FRESH.csv",LIVE_FIELDS,live)
        save_csv(out/"BEHAVIORAL_PAIRS.csv",["replicate","status"],pairs)
        put(out/"BEHAVIORAL_SUMMARY.json",stats)
        lines = ["# Behavioral evaluation","", "Each outcome refers to the stated check. Fixture checks use synthetic inputs. Fresh presentation-order trials form a separate cohort.","",
                 "| Check | Evidence | Status | Observation |","|---|---|---|---|"]
        lines += ["| {test} | {source} | {status} | {observation} |".format(**r) for r in fixed]
        lines += ["","## Menu-order trial pairs","", "Same disposition and archived grounding counts in %d/%d evaluable pairs. %d pairs were scheduled. The plan counterbalances variant order and keeps the case and two-inspection cap fixed." % (k,n,len(pairs)),
                  "", "All scheduled pairs passed: %s. Descriptive 95%% Wilson interval: %s. Repetitions on one previously inspected case limit generalization." % (stats["all_planned_pairs_pass"],stats["descriptive_wilson95"]),
                  "", "Provider invocations: %d. See BEHAVIORAL_FRESH.csv for individual attempts and priced calls. Zero use of the provider in deterministic checks." % stats["live_model_calls"]]
        (out/"BEHAVIORAL_TESTS.md").write_text("\n".join(lines)+"\n")
        put(out/"BEHAVIORAL_SEAL.json",{"files":{p.name:digest(p) for p in out.iterdir() if p.is_file()}})
    print("Behavioral report written:", a.out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="cmd",required=True)
    a = s.add_parser("plan")
    for k in ("kit","work","out"): a.add_argument("--"+k,type=Path,required=True)
    a.add_argument("--lab3",type=Path)
    a.add_argument("--repeats",type=int,default=3)
    a = s.add_parser("run")
    for k in ("plan","out"): a.add_argument("--"+k,type=Path,required=True)
    a.add_argument("--mode",choices=("deterministic","fresh"),required=True)
    a.add_argument("--allow-fresh",action="store_true")
    a.add_argument("--max-model-calls",type=int)
    a = s.add_parser("report")
    for k in ("plan","fixed","out"): a.add_argument("--"+k,type=Path,required=True)
    a.add_argument("--fresh",type=Path)
    args = p.parse_args()
    try: {"plan":config,"run":run,"report":report}[args.cmd](args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        p.exit(1,"Behavioral evaluation stopped: "+str(exc)+"\n")


if __name__ == "__main__":
    main()

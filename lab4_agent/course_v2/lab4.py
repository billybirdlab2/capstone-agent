#!/usr/bin/env python3
"""Run the ME295 course study on the owner's Mac. Python 3.9+, standard library."""
import argparse
import csv
import fcntl
import hashlib
import importlib.util
from functools import lru_cache
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
KIT = Path(os.environ.get("ME295_QUALIFIED_KIT", str(ROOT / "ME295_Lab4_Execution_Kit_v1_2"))).expanduser().resolve()
EXT = ROOT / "extension"
MODEL = "claude-opus-5-5"
STATE = Path.home() / "ME295/lab4-private/course-v21"
SOURCE = ("Supporting_Materials_FINAL.zip", "N25_Repaired_Full_Run_v1_12.zip", "DYLAN_ALL_BRANCHES_BOX_SCORES.zip")
COUNTS = {"fixed":51, "extra-fixed":36, "smoke":1, "diagnose":1, "paired":16, "extra-paired":12, "reliability":25}
CAPS = {"smoke":3, "diagnose":4, "paired":32, "extra-paired":24, "reliability":80}
KIT_INDEX = "660f8210a850463beb473d5b9c24bd364373639bacc202e5f48ad66b3758f657"
RICH_FILES = ("RICH_PER_CASE.csv", "RICH_BY_POLICY.csv", "RICH_PAIRED.csv", "RICH_SUMMARY.json", "RICH_FINDINGS.md",
              "RICH_TRACE_EXCERPTS.json", "RICH_RESULT_SEAL.json")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def save(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")

def run(script, *args, capture=False):
    cmd = [sys.executable, str(script), *map(str, args)]
    result = subprocess.run(cmd, check=True, stdout=subprocess.PIPE if capture else None,
                            text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    return result.stdout

def checksums(base, index):
    seen = set()
    for line in index.read_text().splitlines():
        expected, name = line.split("  ", 1)
        p = (base/name).resolve()
        need(base.resolve() in p.parents and name not in seen, "Invalid package manifest member.")
        need(p.is_file() and digest(p) == expected, "Package file missing or changed: " + name)
        seen.add(name)
    need(bool(seen), "Empty package manifest.")

def verify_kit():
    need(digest(KIT/"SHA256SUMS.txt") == KIT_INDEX, "Bundled v1.2 manifest changed.")
    checksums(KIT, KIT/"SHA256SUMS.txt")
    checksums(ROOT, ROOT/"SHA256SUMS.txt")
    adapter = KIT/"engine/claude_adapter.py"
    if not os.access(adapter, os.X_OK):
        adapter.chmod(adapter.stat().st_mode | 0o100)

def tests():
    for folder in (KIT/"engine", EXT/"tests", ROOT/"tests"):
        subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(folder),
                        "-p", "test_*.py", "-v"], check=True)
    run(KIT/"geometry/test_score.py")

def expected(plan):
    schedule = plan["schedule"]
    beginnings = ["C%02d" % i for i in range(1,9)]
    extra = ["C101","C107","C113","C119","C126","C102"]
    policy = ["native","sam","dino","conditional","fixed1","fixed2"]
    return (plan.get("model") == MODEL and schedule == {
        "fixed":[[c,p] for c in beginnings for p in policy]+[["C09",p] for p in ("fixed1","fixed2","fixed3")],
        "extra-fixed":[[c,p] for c in extra for p in policy],
        "smoke":[["C03","iterative"]], "diagnose":[["C09","iterative"]],
        "paired":[[c,p] for c in beginnings for p in ("single","iterative")],
        "extra-paired":[[c,p] for c in extra for p in ("single","iterative")],
        "reliability":[[c,"iterative"] for _ in range(5) for c in ("C01","C03","C04","C08","C09")]})

def validate_work(work):
    plan = read(work/"study-plan.json")
    lock = read(work/"experiment.lock.json")
    need(expected(plan), "Existing work has another design. Keep it as a separate study.")
    need(read(work/"study-seal.json")["study_plan_sha256"] == digest(work/"study-plan.json")
         and plan["lock_sha256"] == digest(work/"experiment.lock.json")
         and plan["driver_sha256"] == digest(KIT/"study.py")
         and lock["code_sha256"] == digest(KIT/"engine/runner.py")
         and lock["adapter_sha256"] == digest(KIT/"engine/claude_adapter.py")
         and lock["model"] == MODEL
         and plan["reference_sha256"] == digest(work/"offline_only/archived_counts.json"),
         "Study integrity or v1.2 qualification mismatch. Preserve this directory.")
    return lock

def get_config(state):
    path = state/"session.json"
    need(path.is_file(), "Run python3 lab4.py setup first.")
    conf = read(path)
    work = Path(conf["work"])
    need(conf["locked"] == digest(work/"experiment.lock.json"), "Configured lock changed.")
    validate_work(work)
    return conf, work

def find_work(args):
    if args.work:
        return args.work.expanduser().resolve()
    candidates = []
    for p in sorted(args.state.parent.glob("study*")):
        if not (p/"study-plan.json").is_file():
            continue
        plan = read(p/"study-plan.json")
        if expected(plan):
            lock = read(p/"experiment.lock.json")
            if (lock.get("code_sha256"),lock.get("adapter_sha256")) != (digest(KIT/"engine/runner.py"),digest(KIT/"engine/claude_adapter.py")):
                print("Preserved study frozen under a different runner or adapter:",p)
                continue
            validate_work(p)
            candidates.append(p.resolve())
        else:
            print("Preserved separate design:", p)
    if len(candidates) > 1:
        raise ValueError("Multiple matching studies exist. Run setup --work with the intended path: " +
                         ", ".join(str(x) for x in candidates))
    return candidates[0] if candidates else args.state/"study"

@lru_cache(maxsize=2)
def qualified_runner(path):
    spec=importlib.util.spec_from_file_location("lab4_operator_runner",path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def stage_state(work, stage):
    path = work/"runs"/stage
    if not path.exists():
        return "NOT_STARTED", 0, 0
    trials = read(work/"study-plan.json")["schedule"][stage]
    done = calls = 0
    for i, (cid, pol) in enumerate(trials, 1):
        d = path/("%03d" % i)
        if not (d/"seal.json").exists():
            continue
        final, events = qualified_runner(KIT/"engine/runner.py").audit(d)
        need((cid,pol) == (final["case_id"],final["policy"]) and
             final["protocol_sha256"] == digest(work/"experiment.lock.json"), "Mismatched trial identity or protocol.")
        calls += final["model_calls"]
        clean = not any(e["event"] in ("error","tool_error") or
                        (e["event"] == "decision" and not e["valid"]) for e in events)
        if clean and (stage not in CAPS or (final["mode"]=="fresh" and final["valid_model_decisions"])):
            done += 1
    state = "COMPLETE" if done == len(trials) else "INCOMPLETE_OR_FAILED"
    return state, done, calls

def stage_run(work, stage):
    status, _, _ = stage_state(work, stage)
    if status == "COMPLETE":
        print("Reusing completed stage:", stage, flush=True)
        return
    need(status == "NOT_STARTED", "Preserved partial/failed " + stage +
         ". Run python3 lab4.py collect and return the ZIP. No retry was scheduled.")
    print("Running", stage, "with", COUNTS[stage], "planned trials.", flush=True)
    flags = ["--allow-fresh"] if stage in CAPS else []
    run(KIT/"study.py", "run", stage, "--work", work, *flags)
    need(stage_state(work, stage)[0] == "COMPLETE", "Stage incomplete. Use collect.")

def setup(args):
    verify_kit()
    confpath = args.state/"session.json"
    if confpath.exists():
        conf, work = get_config(args.state)
        if args.work:
            need(work == args.work.expanduser().resolve(), "This session is already bound to another study.")
    else:
        sources = args.archives.expanduser().resolve()
        work = find_work(args)
        if not work.exists():
            for name in SOURCE:
                need((sources/name).is_file(), "Missing required archive: " + str(sources/name))
            run(KIT/"study.py","prepare","--work",work,"--lab3",sources/SOURCE[0],
                "--n25",sources/SOURCE[1],"--upstream",sources/SOURCE[2],"--extra-dev","6",
                "--five-cases","--repeats","5")
        lock = validate_work(work)
        conf = {"work":str(work),"archives":str(sources),"locked":digest(work/"experiment.lock.json"),
                "created_utc":stamp(),"model":lock["model"]}
        save(confpath,conf)
    planfile = args.state/"audit-plan/AUDIT_PLAN.json"
    if not planfile.exists():
        run(EXT/"course_audit.py","plan","--kit",KIT,"--work",work,"--out",planfile.parent,
            "--sample-size","20","--seed","ME295-LAB4-MAST-v2-20261128")
    bplan = args.state/"behavior-plan/BEHAVIORAL_PLAN.json"
    if not bplan.exists():
        source = Path(conf["archives"])/SOURCE[0]
        archive_arg = ["--lab3",source] if source.is_file() else []
        run(EXT/"behavioral_tests.py","plan","--kit",KIT,"--work",work,"--out",bplan.parent,"--repeats","3",*archive_arg)
    if not (args.state/"predicate-inventory").exists():
        run(EXT/"predicate_inventory.py","--repo",args.research_root,"--out",args.state/"predicate-inventory")
    stage_run(work,"fixed")
    stage_run(work,"extra-fixed")
    print("Setup complete. The two fixed stages have 87 trials. Fresh study data already present, if any, were preserved.")
    print("Private study:",work)

def status_cmd(args):
    _, work = get_config(args.state)
    for stage, planned in COUNTS.items():
        status, valid, calls = stage_state(work, stage)
        print(f"{stage:12s} {status:21s} {valid}/{planned} technically complete; {calls} sealed adapter attempts")
    print("Study:",work)

def show_smoke(work):
    run(KIT/"check_case.py","--work",work,"--stage","smoke","--case","C03","--policy","iterative")
    path = work/"runs/smoke/001/steps.jsonl"
    if path.is_file() and path.with_name("seal.json").is_file():
        for e in map(json.loads,path.read_text().splitlines()):
            rc = e.get("model_receipt",{})
            if rc.get("error"):
                print("Adapter category:",rc.get("adapter_error", rc["error"]))
            if "usage" in rc:
                print("Research-call usage reported by CLI:", rc["usage"])

def paid(args):
    verify_kit()
    _, work = get_config(args.state)
    lock = validate_work(work)
    if args.cmd == "smoke":
        stages = ["smoke"]
    else:
        need(stage_state(work,"smoke")[0] == "COMPLETE",
             "Main study needs a usable C03 smoke. Use smoke or collect.")
        stages = [args.stage] if args.cmd == "stage" else ["diagnose","paired","extra-paired","reliability"]
    remaining = sum(CAPS[s] for s in stages if stage_state(work,s)[0]=="NOT_STARTED")
    print("Maximum additional attempted model calls in these stages:",remaining,flush=True)
    if remaining:
        need(args.allow_fresh and args.max_model_calls >= remaining,
             "For this fixed batch, supply --allow-fresh and --max-model-calls at least " + str(remaining))
        need(shutil.which("claude"), "Claude CLI missing. Run the PATH export from START_HERE.md.")
        adapter = Path(lock["adapter"])
        need(adapter.is_file() and digest(adapter) == lock["adapter_sha256"] and os.access(adapter,os.X_OK),
             "The exact adapter at the frozen path must be present and executable: "+str(adapter))
    for stage in stages:
        try:
            stage_run(work,stage)
        finally:
            if stage == "smoke":
                show_smoke(work)
    status_cmd(args)

def rich_prepare(args):
    conf, _ = get_config(args.state)
    sources = Path(conf["archives"])
    inv, rich = args.state/"source-inventory", args.state/"rich"
    if not inv.exists():
        opt = ["--n25-status",args.n25_status] if args.n25_status else ["--no-current-n25"]
        for sr in args.source_root:
            opt += ["--source-root",sr]
        run(EXT/"case_builder.py","inspect","--kit",KIT,"--research-root",args.research_root,
            "--lab3",sources/SOURCE[0],"--n25-release",sources/SOURCE[1],*opt,"--out",inv)
    else:
        need(not args.n25_status and not args.source_root, "New sources require a separate inventory; see extension/RICH_REVIEW.md.")
    if not rich.exists():
        run(EXT/"case_builder.py","prepare","--inventory",inv,"--max-cases",5,"--out",rich)
    template = rich/"offline_only/reference_review_template.csv"
    target = template.with_name("reference_review_completed.csv")
    if not target.exists():
        with target.open("xb") as out:
            out.write(template.read_bytes())
    print("Read extension/RICH_REVIEW.md. Complete the private reference worksheet BEFORE any rich decisions:",target)
    print("Source availability report:",inv/"CASE_AVAILABILITY.md")

def rich_run(args):
    verify_kit()
    get_config(args.state)
    rich = args.state/"rich"
    ref = rich/"offline_only/reviewed_reference.json"
    if args.cmd == "rich-fixed":
        if not ref.exists():
            run(EXT/"case_builder.py","review-import","--work",rich,
                "--worksheet",rich/"offline_only/reference_review_completed.csv")
        if not (rich/"diagnostic.lock.json").exists() and not (rich/"runs/fixed").exists():
            run(EXT/"diagnostic_runner.py","freeze","--work",rich,"--kit",KIT,"--model",MODEL,
                "--tool-cap","2","--reference",ref)
        if not (rich/"runs/fixed").exists():
            run(EXT/"diagnostic_runner.py","run","--work",rich,"--policy","fixed")
        run(EXT/"diagnostic_runner.py","audit","--work",rich)
        return
    need(args.allow_fresh, "Fresh rich decisions need --allow-fresh.")
    run(EXT/"diagnostic_runner.py","run","--work",rich,"--policy",args.policy,
        "--allow-fresh","--max-model-calls",args.max_model_calls)

def fresh_behavior(args):
    verify_kit()
    get_config(args.state)
    need(args.allow_fresh, "Fresh behavioral decisions need --allow-fresh.")
    run(EXT/"behavioral_tests.py","run","--plan",args.state/"behavior-plan/BEHAVIORAL_PLAN.json",
        "--mode","fresh","--allow-fresh","--max-model-calls",args.max_model_calls,
        "--out",args.state/"behavioral-fresh")

def reporting_work(work, snap):
    """v1.2 checks final.json before seal.json. Preserve torn attempts and report each as incomplete."""
    torn=[p for p in (work/"runs").glob("*/*/final.json") if not (p.parent/"seal.json").is_file()]
    if not torn:
        return work
    view=snap/"private-incomplete-study-view"
    view.mkdir(mode=0o700)
    for name in ("experiment.lock.json","study-plan.json","study-seal.json","runtime/cases.json","offline_only/archived_counts.json"):
        dst=view/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(work/name,dst)
    qualification=work/"offline_only/archive_qualification.json"
    if qualification.is_file():
        shutil.copyfile(qualification,view/"offline_only/archive_qualification.json")
    cases=read(work/"runtime/cases.json")["cases"]
    (view/"runtime/artifacts").mkdir()
    for case in cases:
        for ref in case["routes"].values():
            name=Path(ref["file"])
            source=(work/"runtime"/name).resolve()
            need(not name.is_absolute() and ".." not in name.parts and (work/"runtime/artifacts").resolve() in source.parents and
                 name.parts[0]=="artifacts" and digest(source)==ref["sha256"],"Invalid source artifact in interrupted study.")
            target=view/"runtime"/name
            target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():
                shutil.copyfile(source,target)
    (view/"runs").mkdir()
    for stage, scheduled in read(work/"study-plan.json")["schedule"].items():
        for i,_ in enumerate(scheduled,1):
            number=f"{i:03d}"
            original=work/"runs"/stage/number
            if not original.exists() and not (original.parent/(number+"_failure.json")).exists():
                continue
            trial=view/"runs"/stage/number
            trial.mkdir(parents=True)
            if (original/"seal.json").is_file():
                for name in ("steps.jsonl","facts.json","final.json","seal.json"):
                    shutil.copyfile(original/name,trial/name)
    print("Reporting",len(torn),"interrupted final write(s) as INCOMPLETE_OR_ERROR. Original receipts are preserved.")
    return view

def compact_receipts(work, snap, audit):
    """Include an actual consecutive feedback example even when it occurs outside smoke/diagnose."""
    with (audit/"TRACE_INDEX.csv").open(newline="",encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    failures=[]
    example=None
    for row in rows:
        stage=row["stage"]
        if stage not in CAPS:
            continue
        path=work/"runs"/stage/("%03d" % int(row["trial"]))
        steps=path/"steps.jsonl"
        if row["status"]=="INCOMPLETE_OR_ERROR":
            failures.append(dict(stage=stage,trial=row["trial"],case=row["case"],category="INCOMPLETE_OR_ERROR",
                                 reason="No verified sealed decision receipt; partial source stays private."))
            continue
        if not (path/"seal.json").is_file() or not steps.is_file():
            continue
        events=[json.loads(line) for line in steps.read_text().splitlines()]
        for e in events:
            if e["event"]!="decision" or not e.get("model_decision") or e.get("valid"):
                continue
            rc=e.get("model_receipt",{})
            code=rc.get("adapter_error")
            if not isinstance(code,str) or not re.fullmatch("[A-Z_]{1,64}",code):
                code=None
            failures.append(dict(stage=stage,trial=row["trial"],case=row["case"],step=e["seq"],
                category=code or ("REJECTED_ACTION" if rc.get("rejected_decision_sha256") else "FAILED_MODEL_TURN"),
                exit_code=rc.get("exit_code") if type(rc.get("exit_code")) is int else None,
                response_limit=rc.get("response_length_exceeded") if type(rc.get("response_length_exceeded")) is bool else None,
                receipt_sha256=e["receipt_sha256"]))
        if example is not None or row["feedback_observed"]!="PASS" or row["contract_pass"]!="PASS":
            continue
        for first,tool,later in zip(events,events[1:],events[2:]):
            if (first["event"]=="decision" and first.get("model_decision") and first["valid"]
                    and tool["event"]=="tool" and later["event"]=="decision" and later.get("model_decision")
                    and later["valid"] and later["packet"]["observed"].get(tool["route"])==tool["observation"]):
                def packet(e):
                    d=e["packet"]
                    return {"step":e["seq"],"observed":d["observed"],"remaining_actions":d["remaining_actions"],
                        "choices":d["choices"],"history":d["history"],"decision":e["decision"],"valid":e["valid"],
                        "receipt_sha256":e["receipt_sha256"],"model":e["model_receipt"]["model"]}
                example={"status":"VERIFIED_FRESH_FEEDBACK","case":row["case"],"stage":stage,"trial":row["trial"],
                    "first":packet(first),"tool":{k:tool[k] for k in ("seq","action","route","observation","artifact_sha256","receipt_sha256")},
                    "second":packet(later),"outcome":row["outcome"],"route":row["route"],
                    "loc":row["loc"],"category":row["category"],"reviewed":row["reviewed"],
                    "source_trace_sha256":digest(steps),"protocol_sha256":digest(work/"experiment.lock.json"),
                    "selection_rule":"first qualifying adjacent sequence in audit index order; illustration only"}
                break
    save(snap/"INTEGRATED_TRACE.json",example or {"status":"NO_VERIFIED_FRESH_FEEDBACK"})
    save(snap/"FAILED_MODEL_TURNS.json",failures)
    return {n:snap/n for n in ("FAILED_MODEL_TURNS.json","INTEGRATED_TRACE.json")}

def latest_snapshot(state):
    paths=sorted((state/"snapshots").glob("*/COLLECTION_COMPLETE.json"))
    need(paths,"Collect a result snapshot first.")
    return paths[-1].parent

def owner_review(args):
    _,work=get_config(args.state)
    snap=latest_snapshot(args.state)
    review=snap/"audit/MAST_REVIEW_COMPLETED.csv"
    if not review.exists():
        with review.open("xb") as out:
            out.write((snap/"audit/MAST_REVIEW_WORKSHEET.csv").read_bytes())
    print("Review the frozen sample and actual traces locally:",snap/"audit")
    print("Local all-trial viewer:",snap/"tables/DEMO_PRIVATE.html")
    print("Edit the copy with the findings you actually checked:",review)
    print("Review guidance: extension/MAST_REVIEW.md and extension/SUBMISSION_REVIEW.md")
    print("To export these reviewed rows, run:")
    import shlex
    print("python3 lab4.py collect --state "+shlex.quote(str(args.state))+" --mast-review "+shlex.quote(str(review))+" --reveal")
    if args.reveal and sys.platform=="darwin":
        subprocess.run(["open","-R",str(review)],check=False)

def snapshot(args):
    verify_kit()
    conf, work = get_config(args.state)
    sid = stamp()
    snap = args.state/"snapshots"/sid
    snap.mkdir(parents=True)
    work = reporting_work(work,snap)
    plan = args.state/"audit-plan/AUDIT_PLAN.json"
    tables, audit = snap/"tables", snap/"audit"
    run(KIT/"study.py","report","--work",work,"--out",tables)
    core = snap/"ME295_Lab4_Course_Return.zip"
    run(KIT/"handoff.py","--work",work,"--tables",tables,"--out",core)
    print("Primary return ZIP available now:",core,flush=True)
    run(EXT/"course_audit.py","analyze","--kit",KIT,"--work",work,
        "--tables",tables,"--plan",plan,"--out",audit)
    audit_zip = snap/"ME295_Lab4_Audit_Return.zip"
    review = ["--review",args.mast_review] if args.mast_review else ["--unreviewed"]
    run(EXT/"course_audit.py","export","--work",work,"--plan",plan,"--analysis",audit,*review,"--out",audit_zip)
    bplan = args.state/"behavior-plan/BEHAVIORAL_PLAN.json"
    fixed, behavior = snap/"behavioral-fixed",snap/"behavioral"
    run(EXT/"behavioral_tests.py","run","--plan",bplan,"--mode","deterministic","--out",fixed)
    fresh = args.state/"behavioral-fresh"
    opt = ["--fresh",fresh] if fresh.exists() else []
    run(EXT/"behavioral_tests.py","report","--plan",bplan,"--fixed",fixed,*opt,"--out",behavior)
    rich = args.state/"rich"
    extras = []
    if (rich/"runs/fixed").exists():
        run(EXT/"score_diagnostics.py","--work",rich,"--reference",rich/"offline_only/reviewed_reference.json",
            "--out",snap/"rich-results")
        extras = ["--rich-results",snap/"rich-results"]
    candidate = snap/"submission-candidate"
    optional = []
    for name,value in (("--templates",args.templates),("--owner-review",args.owner_review),("--n25-status",args.n25_status),("--formatted",args.formatted)):
        if value:
            optional += [name,value]
    run(EXT/"build_submission.py","build","--kit",KIT,"--work",work,"--tables",tables,"--audit",audit,
        "--audit-return",audit_zip,"--behavioral",behavior,*extras,*optional,"--out",candidate)
    run(EXT/"build_submission.py","check","--submission",candidate)
    checks = []
    for stage,case,policy in (("fixed","C03","conditional"),("fixed","C01","conditional"),
                              ("fixed","C09","fixed2"),("smoke","C03","iterative"),("diagnose","C09","iterative")):
        result = run(KIT/"check_case.py","--work",work,"--stage",stage,"--case",case,"--policy",policy,capture=True)
        checks.append(result)
    (snap/"CASE_CHECKS.txt").write_text("\n".join(checks),encoding="utf-8")
    safe_files = {"ME295_Lab4_Course_Return.zip":core, "ME295_Lab4_Audit_Return.zip":audit_zip,
                  "CASE_CHECKS.txt":snap/"CASE_CHECKS.txt"}
    for n in ("BEHAVIORAL_TESTS.md","BEHAVIORAL_RESULTS.csv","BEHAVIORAL_FRESH.csv","BEHAVIORAL_PAIRS.csv",
              "BEHAVIORAL_SUMMARY.json","BEHAVIORAL_SEAL.json"):
        safe_files["behavioral/"+n] = behavior/n
    if extras:
        for n in RICH_FILES:
            safe_files["rich/"+n] = snap/"rich-results"/n
    availability = args.state/"source-inventory/CASE_AVAILABILITY.md"
    if availability.is_file():
        safe_files["rich/CASE_AVAILABILITY.md"] = availability
    for n in ("CANDIDATE_STATUS.json","COURSE_REQUIREMENT_MATRIX.md","N25_STATUS_REVIEWED.json","PREDICATE_ILP_STATUS.md"):
        if (candidate/n).is_file():
            safe_files["status/"+n] = candidate/n
    predicate = args.state/"predicate-inventory/PREDICATE_ILP_STATUS.md"
    if predicate.is_file():
        safe_files["status/PREDICATE_SOURCE_INVENTORY.md"]=predicate
    selectors = compact_receipts(work,snap,audit)
    safe_files.update(selectors)
    summary = read(tables/"run_summary.json")
    ledger = {"collected_utc":sid,"count_protocol_sha256":conf["locked"],
              "count_statuses":summary["observed_statuses"],"model":MODEL,
              "rich_results":bool(extras),"availability_inventory":availability.is_file(),
              "mast_review_input_supplied":bool(args.mast_review),
              "current_n25_input_supplied":bool(args.n25_status), "template_input_supplied":bool(args.templates),
              "owner_review_input_supplied":bool(args.owner_review),
              "python":platform.python_version(),"system":platform.system(),"cli_version":None,
              "release_manifest_sha256":digest(ROOT/"SHA256SUMS.txt")}
    cli = shutil.which("claude")
    if cli:
        try:
            p = subprocess.run([cli,"--version"],capture_output=True,text=True,timeout=10)
            if p.returncode==0:
                m=re.match(r'^[0-9]+\.[0-9]+\.[0-9]+',p.stdout)
                if m: ledger["cli_version"]=m.group(0)
        except (OSError,subprocess.SubprocessError):
            pass
    save(snap/"RETURN_STATUS.json",ledger)
    safe_files["RETURN_STATUS.json"]=snap/"RETURN_STATUS.json"
    args.output_dir.mkdir(exist_ok=True,parents=True)
    out = args.output_dir/("ME295_Lab4_Return_"+sid+".zip")
    with ZipFile(out,"x",compression=ZIP_DEFLATED) as z:
        lines=[]
        for name,p in sorted(safe_files.items()):
            need(p.is_file() and not p.is_symlink(), "Missing return file: "+name)
            z.write(p,name)
            lines.append(digest(p)+"  "+name)
        z.writestr("SHA256SUMS.txt","\n".join(lines)+"\n")
    with ZipFile(out) as z:
        need(z.testzip() is None and out.stat().st_size<=30_000_000,"Review ZIP integrity or size.")
    print("Owner review worksheet:",audit/"MAST_REVIEW_WORKSHEET.csv")
    print("Local report/demo candidate:",candidate)
    print("Review the ZIP, then attach it to this conversation:\n"+str(out))
    print("ZIP SHA-256:",digest(out))
    save(snap/"COLLECTION_COMPLETE.json",{"return_file":str(out),"sha256":digest(out)})
    if args.reveal and sys.platform=="darwin":
        subprocess.run(["open","-R",str(out)],check=False)

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    for name,help_text in [
        ("test","Check release hashes and all deterministic test suites."),
        ("setup","Freeze or reuse the 15-case design, predeclare audits and run 87 fixed baselines."),
        ("status","Show scheduled and completed stages."),
        ("smoke","Run one C03 trial (up to three fresh decisions)."),
        ("main-study","Run remaining primary stages (up to 140 fresh decisions)."),
        ("stage","Run just one remaining predeclared stage; collect after any stage."),
        ("rich-prepare","Inventory source evidence and create a private blind review sheet."),
        ("rich-fixed","Import owner-reviewed references, freeze rich protocol and run fixed cases."),
        ("rich-live","Run one frozen rich policy with an explicit call cap."),
        ("behavior-live","Run optional frozen behavioral perturbations with an explicit cap."),
        ("review","Find the sampled traces and create a writable owner review sheet."),
        ("collect","Build tables, audit, local report/demo and a timestamped ZIP to attach.")]:
        s=sub.add_parser(name,help=help_text)
        s.add_argument("--state",type=Path,default=STATE,help="Private workflow session directory")
        if name=="setup":
            s.add_argument("--research-root",type=Path,default=Path.home()/"helios-agent")
            s.add_argument("--archives",type=Path,default=Path.home()/"Downloads")
            s.add_argument("--work",type=Path,help="Exact expanded v1.2 study path to reuse or create")
        if name in ("smoke","main-study","stage","rich-live","behavior-live"):
            s.add_argument("--allow-fresh",action="store_true")
            s.add_argument("--max-model-calls",type=int,default=0)
        if name=="stage":
            s.add_argument("stage",choices=("diagnose","paired","extra-paired","reliability"))
        if name=="rich-live":
            s.add_argument("--policy",choices=("single","iterative"),required=True)
        if name=="rich-prepare":
            s.add_argument("--research-root",type=Path,default=Path.home()/"helios-agent")
            s.add_argument("--source-root",type=Path,action="append",default=[])
        if name in ("rich-prepare","collect"):
            s.add_argument("--n25-status",type=Path)
        if name=="collect":
            s.add_argument("--output-dir",type=Path,default=Path.home()/"Downloads")
            s.add_argument("--mast-review",type=Path)
            s.add_argument("--owner-review",type=Path)
            s.add_argument("--templates",type=Path)
            s.add_argument("--formatted",type=Path,help="Owner-approved course-formatted report and slide files")
        if name in ("review","collect"):
            s.add_argument("--reveal",action="store_true")
    return p

def main():
    args=parser().parse_args()
    os.umask(0o077)
    if args.cmd=="test":
        verify_kit()
        tests()
        return
    args.state=args.state.expanduser().resolve()
    args.state.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (args.state/"workflow.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another lab4.py command is using this private session. Wait for it to finish.")
        if args.cmd=="setup":
            setup(args)
        elif args.cmd=="status":
            status_cmd(args)
        elif args.cmd in ("smoke","main-study","stage"):
            paid(args)
        elif args.cmd=="rich-prepare":
            rich_prepare(args)
        elif args.cmd in ("rich-fixed","rich-live"):
            rich_run(args)
        elif args.cmd=="review":
            owner_review(args)
        elif args.cmd=="behavior-live":
            fresh_behavior(args)
        else:
            snapshot(args)

if __name__=="__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        print("Lab 4 stopped:",exc,file=sys.stderr)
        print("Original runs are preserved. For an existing study, use python3 lab4.py collect.",file=sys.stderr)
        sys.exit(1)

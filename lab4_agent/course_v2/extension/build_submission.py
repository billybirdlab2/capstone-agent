#!/usr/bin/env python3
"""Build, verify and package a local evidence-backed course candidate; never submit it."""
import argparse
import csv
import hashlib
import html
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from behavioral_tests import feedback
from course_outputs import csvrows, digest, load, output_dir, put, require, save_csv, verify_kit
from submission_render import render

THIS = Path(__file__).resolve().parent
TABLES = ["results_by_case.csv","results_by_policy.csv","paired_differences.csv","reliability_trials.csv",
          "failure_cases.csv","resource_usage.csv","run_summary.json"]
AUDIT_CSV = ["RELIABILITY_INTERVALS.csv","PAIRWISE_ANALYSIS.csv","RESOURCE_SUMMARY.csv","PASS_ALL_FIVE.csv"]
OWNER_FLAGS = ["reviewed_positive_negative_escalation","checked_independent_scores","checked_privacy","confirmed_ai_declaration",
               "verified_staff_access","reviewed_codegrade_instructions","verified_template_fields","checked_rendered_pages_slides"]
FINAL_DOCS = ["Lab_Report_4_Welch_FINAL.pdf","Lab_Report_4_Welch_FINAL.docx","Lab4_demo_slides_FINAL.pptx"]
ALLOWED = set(TABLES + AUDIT_CSV + FINAL_DOCS + ["START_HERE.md","RESULTS.md","COURSE_REQUIREMENT_MATRIX.md","RELIABILITY_REPORT.md",
   "MAST_AUDIT.csv","MAST_STATUS.md","BEHAVIORAL_TESTS.md","READINESS.md","DATA_POLICY.md","PERMISSIONS.md","LIMITS.md","CHANGELOG.md",
   "PREDICATE_ILP_STATUS.md","N25_STATUS_REVIEWED.json","CLAIM_EVIDENCE_MAP.csv","OWNER_VERIFICATION.md","FINAL_EVIDENCE_AUDIT.md",
   "FINAL_SUBMISSION_CHECKLIST.md","AI_USE_DECLARATION.md","COMPONENT_IO.csv","DEMO_EVIDENCE.html","LOG.md","CANDIDATE_STATUS.json",
   "Lab_Report_4_Welch_Candidate.html","Lab_Report_4_Welch_Candidate.md","Lab_Report_4_Welch_Candidate.docx","Lab_Report_4_Welch_Candidate.pdf",
   "Lab4_demo_slides_Candidate.html","Lab4_demo_slides_Candidate.pptx","Lab4_demo_slides_Candidate.pdf","ME295_Lab4_Supporting_Materials.zip",
   "RESULT_FIGURE.html","MANIFEST.json","SHA256SUMS.txt","TEMPLATE_INVENTORY.csv","RENDER_STATUS.json"])
SAFE_ENUM = re.compile(r"^[A-Za-z0-9_.:-]{1,100}$")


def uint(obj):
    return type(obj) is int and obj >= 0


def bound_token(x):
    require(isinstance(x,str) and SAFE_ENUM.fullmatch(x),"Unsafe field in reviewed status")
    return x


def verify_table_inputs(args, study):
    """Verify report membership AND every reported numeric cell against an independent fresh materialization."""
    with tempfile.TemporaryDirectory() as td:
        new = Path(td)/"tables"
        # v1.2 report re-audits each sealed trace, joins the pinned private archive, and accounts for unrun cells.
        p = subprocess.run([sys.executable,str(args.kit/"study.py"),"report","--work",str(args.work),"--out",str(new)],
                           capture_output=True,text=True)
        require(p.returncode == 0,"Rebuilding tables from the frozen study failed; run study.py report to inspect the failure locally")
        for name in TABLES:
            require(digest(new/name) == digest(args.tables/name), "Stale or changed input table: "+name)


def verified_file(folder, seal, name):
    path = folder/name
    require(not path.is_symlink() and path.resolve().parent == folder.resolve(),"Invalid result path")
    require(load(folder/seal)["files"].get(name) == digest(path), "Evidence seal mismatch: "+name)
    return path


def owner_review(path, protocol):
    if path is None:
        return None
    obj = load(path)
    allowed = set(OWNER_FLAGS+["protocol_sha256","reviewer","review_date","repository_url","code_commit","templates","approved_documents"])
    require(set(obj) == allowed and obj["protocol_sha256"] == protocol, "Owner review schema or study binding differs")
    require(all(type(obj[k]) is bool for k in OWNER_FLAGS),"Owner checks must be explicit booleans")
    require(isinstance(obj["reviewer"],str) and re.fullmatch(r"[A-Za-z][A-Za-z .’'-]{0,62}",obj["reviewer"]), "Reviewer name invalid")
    date.fromisoformat(obj["review_date"])
    if obj["repository_url"]:
        require(re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/tree/[A-Za-z0-9_./-]+)?",obj["repository_url"]), "Repository URL must be a GitHub URL without credentials, query or fragment")
    if obj["code_commit"]:
        require(re.fullmatch(r"[0-9a-f]{40}",obj["code_commit"]), "Expected complete code/evidence Git revision")
    for m in ("templates","approved_documents"):
        require(isinstance(obj[m],dict) and all(isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) for v in obj[m].values()),"Reviewed digest mapping invalid")
    require(set(obj["templates"]) <= {"report","demo"} and set(obj["approved_documents"]) <= set(FINAL_DOCS), "Unknown template/document role")
    return obj


def verify_templates(folder, review):
    if not folder:
        return [], False
    require(folder.is_dir(), "Templates folder missing")
    rows = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in (".docx",".pptx",".pdf",".md",".txt",".tex"):
            sha = digest(path)
            role = next((k for k,v in (review["templates"] if review else {}).items() if v==sha), "unmapped")
            # Export digests and formats, never template contents or filenames.
            rows.append(dict(role=role,format=path.suffix.lower(),sha256=sha))
    return rows, {"report","demo"} <= {r["role"] for r in rows}


def final_docs(root, review, destination):
    if root is None:
        return False
    require(root.is_dir() and review and review["checked_privacy"] and review["checked_rendered_pages_slides"] and review["verified_template_fields"], "Formatted outputs need explicit owner privacy, layout and template verification")
    require(set(review["approved_documents"]) == set(FINAL_DOCS), "Review must bind each of the three approved formatted documents")
    for name in FINAL_DOCS:
        p = root/name
        require(p.is_file() and not p.is_symlink() and digest(p)==review["approved_documents"][name], "Reviewed final document changed or is missing: "+name)
        if name.endswith(".pdf"):
            require(p.read_bytes().startswith(b"%PDF-"),"Invalid PDF")
        else:
            with ZipFile(p) as z:
                actual = "word/document.xml" if name.endswith(".docx") else "ppt/presentation.xml"
                require(actual in z.namelist() and z.testzip() is None,"Invalid formatted Office package")
        shutil.copyfile(p,destination/name)
    return True


def current_n25(path):
    if not path:
        return {"collection_state":"UNAVAILABLE","qualification":"UNVERIFIED","verified_frame_count":None}
    obj = load(path)
    out = {}
    # Only standardized status tokens, UTC stamp, gate enums and reviewed integer counts can leave this function.
    for key in ("collection_state","qualification","cohort_completion","qualifying_inter_refresh_masks"):
        if key in obj:
            value = obj[key]
            out[key] = value if isinstance(value,str) and value in {
                "PASS","FAIL","BLOCKED","UNVERIFIED","RUNNING","PARTIAL","NOT_RUN","UNKNOWN","COMPLETE","INCOMPLETE","OBSERVED","UNAVAILABLE","WRAPPERS_EXITED_ZERO_REVIEW_OUTPUT","PARTIAL_OR_BLOCKED"
            } else "UNVERIFIED"
    if "observed_utc" in obj:
        require(isinstance(obj["observed_utc"],str) and re.fullmatch(r"[0-9T:+.Z-]{10,36}",obj["observed_utc"]), "Invalid N25 observation timestamp")
        out["observed_utc"] = obj["observed_utc"]
    for k in ("verified_frame_count","scheduled_frames","committed_frames","last_committed_frame","visible_nonrefresh","scheduled_nonrefresh"):
        if k in obj:
            require(obj[k] is None or uint(obj[k]), "N25 counter invalid: "+k)
            out[k] = obj[k]
    for key in ("release","attempt_alias"):
        if key in obj:
            # Only bounded version numbers and opaque numeric aliases are shareable.
            value = obj[key]
            pattern = r"v?[0-9]{1,4}(?:[._-][0-9]{1,5}){0,3}" if key=="release" else r"(?:A|attempt[-_]?)?[0-9]{1,9}"
            out[key] = value if isinstance(value,str) and re.fullmatch(pattern,value,re.I) else "UNVERIFIED"
    if "cutoff_pts_s" in obj:
        v=obj["cutoff_pts_s"]
        require(v is None or type(v) in (int,float) and math.isfinite(v) and v>=0, "Invalid cutoff PTS")
        out["cutoff_pts_s"]=v
    for k in ("Q0","Q1","Q2","Q3","Q4"):
        if k in obj:
            require(obj[k] in ("PASS","FAIL","BLOCKED","RUNNING","UNVERIFIED","NOT_RUN"),"Unknown gate")
            out[k] = obj[k]
    out.setdefault("qualification","UNVERIFIED")
    out.setdefault("collection_state","UNVERIFIED")
    return out


def table(rows, cols):
    return "\n".join(["| "+" | ".join(cols)+" |","|"+"---|"*len(cols)] +
                     ["| "+" | ".join(str(r.get(c,"")) for c in cols)+" |" for r in rows])


def md(out,name,title,body):
    (out/name).write_text("# "+title+"\n\n"+body.strip()+"\n",encoding="utf-8")


def figure(out, aggregates):
    parts = []
    for r in aggregates:
        if r["scope"] != "spatial_summary" or not int(r["scored"]):
            continue
        den = int(r["scored_reviewed"] or 0)
        if not den:
            continue
        lab = html.escape(r["stage"]+" / "+r["policy"])
        for k,unit in (("loc","localization"),("category","category-aware")):
            n = int(r[k])
            parts.append('<tr><td>'+lab+'</td><td>'+unit+'</td><td><meter min="0" max="1" value="'+str(n/den)+'"></meter></td><td>'+str(n)+' / '+str(den)+'</td></tr>')
    (out/"RESULT_FIGURE.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Reviewed-object recall</title><style>body{font:17px system-ui;margin:3vw}td,th{padding:.3em 1em;text-align:left}meter{width:180px}</style><h1>Reviewed-object recall</h1><p>Each bar uses only scored runs within its labelled stage. Repeated cases share references. See RESULTS.md and results_by_policy.csv for the scheduled and scored denominators.</p><table><tr><th>Stage and policy</th><th>Measure</th><th>Proportion</th><th>Matched / reviewed</th></tr>'+''.join(parts)+'</table></html>')


def compact_io(runner,work,rows):
    chosen = None
    for r in sorted(rows,key=lambda x: (x["stage"]!="smoke", x["stage"],int(x["trial"]))):
        if r["status"] != "SEALED" or r["stage"] in ("fixed","extra-fixed"):
            continue
        path = work/"runs"/r["stage"]/("%03d"%int(r["trial"]))
        final, events = runner.audit(path)
        if final["mode"]=="fresh" and feedback(events):
            with tempfile.TemporaryDirectory() as td:
                runner.replay(argparse.Namespace(lock=work/"experiment.lock.json",source=path,out=Path(td)/"replay"))
            chosen = (r,path,final,events)
            break
    genuine = chosen is not None
    if chosen is None:
        # A real, fixed-policy replay still demonstrates source/tool/evaluator I/O when the fresh milestone is pending.
        archived = next((r for r in rows if (r["stage"],r["case"],r["policy"],r["status"]) == ("fixed","C03","conditional","SEALED")), None)
        if archived is None:
            return [], None
        path=work/"runs"/"fixed"/("%03d"%int(archived["trial"]))
        final,events=runner.audit(path)
        require(final["mode"]=="fixed","Expected an archived fixed comparator")
        with tempfile.TemporaryDirectory() as td:
            runner.replay(argparse.Namespace(lock=work/"experiment.lock.json",source=path,out=Path(td)/"replay"))
        chosen=archived,path,final,events
    r,path,f,events = chosen
    desc = []
    for e in events:
        if e["event"] in ("initial","tool"):
            obs = {k:v for k,v in e["observation"].items() if type(v) in (int,float,bool) or (k=="status" and v in ("available","missing","failed"))}
            desc.append(dict(seq=e["seq"],component="initial observation" if e["event"]=="initial" else "registered evidence tool",
                             input=e["route"],output=json.dumps(obs,sort_keys=True),receipt=e["receipt_sha256"]))
        if e["event"]=="decision":
            p = e["packet"]
            inp = dict(choices=p["choices"],remaining_actions=p["remaining_actions"],observed=p["observed"],history=p["history"])
            # This projection only follows a successful exact replay of a qualified count/qualification case.
            require(p["kind"] in ("spatial_summary","qualification"),"Demo packet schema not approved")
            desc.append(dict(seq=e["seq"],component="fresh model decision" if genuine else "fixed policy decision",input=json.dumps(inp,sort_keys=True),
                             output=json.dumps(e["decision"] if e["valid"] else None,sort_keys=True),receipt=e["receipt_sha256"]))
    desc.append(dict(seq="final",component="terminal output",input=f["selected_route"] or "none",output=f["outcome"],receipt=digest(path/"final.json")))
    desc.append(dict(seq="score",component="independent archive join",input=f["selected_artifact_sha256"] or "no selected artifact",
                     output="loc {loc}; category {category}; reviewed {reviewed}".format(**r) if r["scope"]=="spatial_summary" else "component observation only; global qualification separate",receipt=digest(work/"offline_only/archived_counts.json") if r["scope"]=="spatial_summary" else digest(work/"offline_only/archive_qualification.json")))
    return desc,r if genuine else None


def checked_audit_return(path, protocol, audit, index):
    if path is None:
        return 0, None
    with ZipFile(path) as z:
        require(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()), "Audit ZIP corrupt or duplicate members")
        data = json.loads(z.read("AUDIT_SUMMARY.json"))
        expected = "".join(hashlib.sha256(z.read(name)).hexdigest()+"  "+name+"\n" for name in sorted(set(z.namelist())-{"SHA256SUMS.txt"}))
        require(expected == z.read("SHA256SUMS.txt").decode(), "Audit ZIP checksum mismatch")
        plan = json.loads(z.read("AUDIT_PLAN.json"))
        require(plan["bind"]["protocol_sha256"] == protocol and hashlib.sha256(z.read("AUDIT_PLAN.json")).hexdigest()==audit["audit_plan_sha256"]
                and data["source_table_sha256"]==audit["source_table_sha256"], "Audit export belongs to another study/snapshot")
        n = data.get("sample_reviewed")
        require(uint(n) and n <= len(index), "Audit export review count invalid")
        rows = list(csv.DictReader(io.StringIO(z.read("MAST_AUDIT.csv").decode("utf-8"))))
        # Export small strictly typed columns. The reviewed audit return retains its full owner-approved worksheet.
        allowed = ["sample_id","stage","trial","case","policy","review_status","mast_code","trace_digest"]
        filtered = []
        for row in rows:
            selected = {k:row[k] for k in allowed}
            require(all(v == "" or SAFE_ENUM.fullmatch(v) for v in selected.values()), "Non-enumerated string in projected audit")
            filtered.append(selected)
        return n, (allowed, filtered)


def write_zip(path, root, files):
    with ZipFile(path,"x",compression=ZIP_DEFLATED) as z:
        for name in sorted(files):
            require(name in ALLOWED and (root/name).is_file() and not (root/name).is_symlink(),"Unexpected candidate file")
            z.write(root/name,name)


def build(a):
    kit,work = a.kit.resolve(),a.work.resolve()
    runner,study,plan = verify_kit(kit,work)
    protocol = plan["lock_sha256"]
    verify_table_inputs(a,study)
    current = csvrows(a.tables/"results_by_case.csv")
    ag = csvrows(a.tables/"results_by_policy.csv")
    spend = csvrows(a.tables/"resource_usage.csv")
    scopes = Counter(r["status"] for r in current)
    calls = sum(int(r["model_calls"] or 0) for r in current)
    priced = [float(r["cost_usd_cli"]) for r in spend if r["cost_usd_cli"]]
    priced_text = ("$%.6f across %d priced receipts" % (sum(priced), len(priced))) if priced else "No priced research receipts"
    fresh = [r for r in current if r["stage"] not in ("fixed","extra-fixed")]
    verified_file(a.audit,"ANALYSIS_SEAL.json","TRACE_INDEX.csv")
    idx = csvrows(a.audit/"TRACE_INDEX.csv")
    require(len(idx)==len(current) and {(r["stage"],r["trial"],r["case"],r["policy"],r["final_sha256"]) for r in idx}
            == {(r["stage"],r["trial"],r["case"],r["policy"],r["sha256"]) for r in current}, "Audit and table schedule/final hashes differ")
    audit = load(verified_file(a.audit,"ANALYSIS_SEAL.json","AUDIT_SUMMARY.json"))
    require(audit["source_table_sha256"]==digest(a.tables/"results_by_case.csv") and audit["reference_sha256"]==plan["reference_sha256"], "Audit source table or reference binding differs")
    complete_review, mast_rows = checked_audit_return(a.audit_return,protocol,audit,idx)
    available = audit["sample_available"]
    scheduled = audit["sample_scheduled"]
    require(uint(available) and uint(scheduled) and complete_review<=available<=scheduled,"Bad sample count")
    review = owner_review(a.owner_review,protocol)
    trows, tbound = verify_templates(a.templates, review)
    n25 = current_n25(a.n25_status)
    beh = {}
    if a.behavioral:
        beh = load(verified_file(a.behavioral,"BEHAVIORAL_SEAL.json","BEHAVIORAL_SUMMARY.json"))
        require(beh["protocol_sha256"]==protocol,"Behavioral study differs")
        require(all(uint(beh[k]) for k in ("deterministic_pass","deterministic_fail","deterministic_unverified","live_trials_attempted","live_model_calls")),"Behavioral summary invalid")
    rich = {}
    if a.rich_results:
        src = a.rich_results/"RICH_SUMMARY.json"
        raw = load(verified_file(a.rich_results,"RICH_RESULT_SEAL.json","RICH_SUMMARY.json"))
        rseal=load(a.rich_results/"RICH_RESULT_SEAL.json")
        require(rseal["protocol_sha256"]==raw["protocol_sha256"],"Rich score and code protocol differ")
        for name in ("RICH_PER_CASE.csv","RICH_BY_POLICY.csv","RICH_PAIRED.csv","RICH_FINDINGS.md"):
            verified_file(a.rich_results,"RICH_RESULT_SEAL.json",name)
        for k in ("cases","scheduled","completed","not_run","fresh_model_calls","valid_model_decisions","multistep_traces","reviewed_cases","unreviewed_cases"):
            require(uint(raw[k]),"Rich result counter invalid")
            rich[k]=raw[k]
        require(rich["completed"]+rich["not_run"]<=rich["scheduled"],"Rich run count inconsistent")
    desc, demo = compact_io(runner,work,current)
    counts = Counter(r["stage"] for r in current if r["status"]=="SEALED")
    breaks = [r for r in current if r["case"]=="C01" and r["policy"]=="sam" and r["stage"]=="fixed" and r["status"]=="SEALED"]
    broken = ("Archived C01 SAM emitted %s proposals and matched %s of %s reviewed objects." % (
        breaks[0]["predictions"],breaks[0]["loc"],breaks[0]["reviewed"])) if breaks else "C01 SAM example pending a scored fixed run."
    accepted = sum(r["status"]=="SEALED" for r in fresh)
    rel_rows = [r for r in fresh if r["stage"]=="reliability"]
    paired_rows = [r for r in fresh if r["stage"] in ("paired","extra-paired")]
    compared = sum(r["loc"]!="" for r in paired_rows)
    paired_all = bool(compared) and compared == len(paired_rows)
    model = plan["model"]
    statements = {
        "scope": "The study asks whether a model can choose which archived detector output to inspect and when to stop. Each spatial case begins with a native count. The model can inspect alternatives, select an observed eligible route or request human review.",
        "methods": "The iterative policy has two additional spatial tool inspections. Its matched fixed2 baseline uses the same budget. The single-decision and fixed1 policies get one additional inspection. Evaluation joins the selected artifact digest to separately archived, partially reviewed localization and category matches.",
        "results": "%d scheduled case-policy trials; %d sealed without technical failure; %d sealed technical failures; %d not run; %d incomplete or error. %d/%d scheduled fresh trials sealed without technical failure." % (
            len(current),scopes["SEALED"],scopes["SEALED_TECHNICAL_FAILURE"],scopes["NOT_RUN"],scopes["INCOMPLETE_OR_ERROR"],accepted,len(fresh)),
        "pairs": "%d/%d scheduled fresh spatial comparator rows have a grounding score. Read PAIRWISE_ANALYSIS.csv for matched differences and common denominators." % (compared,len(paired_rows)),
        "repeat": "%d/%d scheduled reliability trials sealed without a technical failure. Audit sample: %d scheduled, %d with traces and %d recorded as reviewed in the supplied return." % (counts["reliability"],len(rel_rows),scheduled,available,complete_review),
        "demo": ("Verified multistep feedback on {stage} trial {trial}, case {case}, policy {policy}. Terminal disposition: {outcome}. See COMPONENT_IO.csv for packets, tool responses, choices and the scored output.").format(**demo) if demo else "A sealed real model inspection followed by a matching tool receipt and subsequent valid model decision has yet to be demonstrated in this study.",
        "resources": "%d research adapter invocations. %s; %d adapter invocations lack a priced receipt. Research and transport-probe costs are recorded separately." % (calls,priced_text,calls-len(priced)),
        "rich": ("Richer diagnostic study: %d/%d completed; %d reviewed references; %d multistep traces." % (rich["completed"],rich["scheduled"],rich["reviewed_cases"],rich["multistep_traces"])) if rich else "Richer component-diagnosis results unavailable to this build. Complete the source inspection and independent reference review, then supply the scored result directory or record the specific source blocker.",
        "beh": ("Deterministic checks: %d passed, %d failed, %d unverified. Fresh perturbation trials attempted: %d with %d adapter invocations." % (beh["deterministic_pass"],beh["deterministic_fail"],beh["deterministic_unverified"],beh["live_trials_attempted"],beh["live_model_calls"])) if beh else "Behavioral evaluation unavailable to this build.",
        "limits":"All spatial observations are development cases. Archived counts support partial reviewed-object recall. Selection of a nonempty detector output does not certify localization, a worker relationship or safety. Archived N25 component checks establish neither tracking accuracy nor a current release-wide pass.",
        "next":"Week 1: inspect the positive, weak-output and escalation cases, review the blinded trace sample, and resolve discrepancies against the independent records. Week 2: acquire approved group-held-out cases and relational labels, then evaluate a fixed predicate learner with the same splits and settings.",
        "ai":"ChatGPT assisted with study design, implementation, evidence packaging and this candidate narrative. The fresh decision model pinned in the study is "+model+". Provider invocations are counted from sealed research receipts. The student must confirm their own execution, source checks, revisions and any other AI use in the official declaration."
    }
    with output_dir(a.out) as out:
        ready_docs = final_docs(a.formatted,review,out)
        oversight = bool(review and all(review[k] for k in OWNER_FLAGS) and review["repository_url"] and review["code_commit"])
        gates = [
         ("Course format", "PASS" if tbound and ready_docs else "UNVERIFIED","TEMPLATE_INVENTORY.csv and owner-verified formatted report plus demo"),
         ("Frozen protocol", "PASS","run_summary.json and verified v1.2 package digests"),
         ("Independent reference and limits","PASS","results_by_case.csv and verified offline archive digest"),
         ("Integrated feedback", "PASS" if demo else "INCOMPLETE","COMPONENT_IO.csv and zero-call replay"),
         ("Fair paired comparison", "PASS" if paired_all else "PARTIAL","PAIRWISE_ANALYSIS.csv"),
         ("Repeated stochastic trials","PASS" if rel_rows and counts["reliability"]==len(rel_rows) else "PARTIAL","RELIABILITY_INTERVALS.csv and case-level denominator"),
         ("Failure example","PASS" if breaks and breaks[0]["loc"]=="0" and int(breaks[0]["predictions"])>0 else "UNVERIFIED","RESULTS.md and independent C01 counts"),
         ("Human and repository review","PASS" if oversight else "UNVERIFIED","OWNER_VERIFICATION.md"),
         ("Behavior checks","PASS" if beh and beh["deterministic_fail"]==0 and beh["deterministic_unverified"]==0 else "PARTIAL","BEHAVIORAL_TESTS.md"),
         ("Extended MAST sample","PASS" if complete_review>=20 else "PARTIAL","MAST_STATUS.md. Extended audit tracked separately from the core lab."),
         ("Richer evidence","PASS" if rich and rich["multistep_traces"] and rich["reviewed_cases"] else "PARTIAL","Optional broader scientific scope tracked separately.")]
        core_ready = all(g[1]=="PASS" for g in gates[:9])
        verdict = "READY_FOR_OWNER_SUBMISSION" if core_ready else "NOT_READY"
        sections = [("Research question",[statements["scope"]]),("Changes since Lab Report 3",[statements["methods"],statements["demo"]]),
          ("Observed results",[statements["results"],statements["pairs"],broken]),
          ("Repeated trials and behavioral evidence",[statements["repeat"],statements["beh"]]),
          ("N25 and component diagnosis",[statements["rich"],"Current N25 collection state: "+n25["collection_state"]+"."]),
          ("Costs and limitations",[statements["resources"],statements["limits"]]),("Next two weeks",[statements["next"]]),("AI use declaration",[statements["ai"]])]
        # Include actual scientific numerator/denominator and score coverage, independent of success/ties.
        for r in ag:
            if r["scope"]=="spatial_summary" and r["policy"] in ("iterative","fixed2","single","fixed1") and int(r["scored"]):
                sections[2][1].append("%s / %s: %s of %s planned trials scored. Localization %s/%s, category-aware %s/%s." % (
                   r["stage"],r["policy"],r["scored"],r["scheduled"],r["loc"],r["scored_reviewed"],r["category"],r["scored_reviewed"]))
        slides=[("Which evidence should the agent inspect?",[statements["scope"]]),("How the agent and baselines run",[statements["methods"]]),
                ("A recorded research trajectory",[statements["demo"]]),("Scored outputs and failure cases",[statements["results"],broken]),
                ("Comparison at matched budgets",[statements["pairs"]]+sections[2][1][3:5]),
                ("Reliability and behavior",[statements["repeat"],statements["beh"]]),("Tracking and stronger evidence",[statements["rich"],"Current N25 collection state: "+n25["collection_state"]+"."]),
                ("Cost, limits and next work",[statements["resources"],statements["next"]])]
        if demo:
            for e in desc:
                if e["component"]=="fresh model decision":
                    d=json.loads(e["output"]); p=json.loads(e["input"])
                    lines=["Observed routes: "+", ".join(p["observed"])+". Additional tool actions available: "+str(p["remaining_actions"])+".",
                           "Model decision: %s %s (%s)."%(d["action"],d["target"] or "",d["reason"])]
                elif e["component"] in ("initial observation","registered evidence tool"):
                    lines=["Requested route: "+e["input"]+".","Returned evidence: "+e["output"]]
                else: lines=["Input: "+e["input"],"Output: "+e["output"]]
                slides.insert(3+desc.index(e),("Step "+str(e["seq"])+" / "+e["component"],lines))
        versions=render(out,sections,slides)
        put(out/"RENDER_STATUS.json",versions)
        for name in TABLES: shutil.copyfile(a.tables/name,out/name)
        for name in AUDIT_CSV:
            p=verified_file(a.audit,"ANALYSIS_SEAL.json",name)
            shutil.copyfile(p,out/name)
        figure(out,ag)
        save_csv(out/"COMPONENT_IO.csv",["seq","component","input","output","receipt"],desc)
        trace_table = "<p>"+html.escape(statements["demo"])+"</p>"
        if desc and not demo:
            trace_table += "<p>Shown below: actual C03 fixed conditional comparator replay (zero model calls).</p>"
        for e in desc:
            trace_table += "<h2>"+html.escape(str(e["seq"])+" / "+e["component"])+"</h2><p>Input</p><pre>"+html.escape(e["input"])+"</pre><p>Output</p><pre>"+html.escape(e["output"])+"</pre><small>"+html.escape(e["receipt"])+"</small>"
        (out/"DEMO_EVIDENCE.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Research trace replay</title><style>body{max-width:56rem;margin:2em auto;padding:1em;font:16px system-ui}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#eef4f4;padding:1em}</style><h1>Archived research trace</h1>'+trace_table+"</html>",encoding="utf-8")
        md(out,"RESULTS.md","Observed results","\n\n".join([statements["results"],statements["pairs"],broken,statements["resources"],table(ag,["stage","policy","scope","scheduled","scored","loc","category","scored_reviewed"])]))
        md(out,"RELIABILITY_REPORT.md","Reliability",statements["repeat"]+"\n\nSee RELIABILITY_INTERVALS.csv for interval endpoints and denominators and PASS_ALL_FIVE.csv for case-level joint outcomes.")
        if mast_rows:
            save_csv(out/"MAST_AUDIT.csv",*mast_rows)
        md(out,"MAST_STATUS.md","Human trace review",statements["repeat"]+"\n\nThe separately reviewed audit ZIP is the source for individual classifications and proposed fixes.")
        # Only predeclared, machine-derived or owner-authorized status fields enter this candidate.
        md(out,"BEHAVIORAL_TESTS.md","Behavioral checks",statements["beh"])
        put(out/"N25_STATUS_REVIEWED.json",n25)
        save_csv(out/"TEMPLATE_INVENTORY.csv",["role","format","sha256"],trows)
        g_rows=[dict(requirement=g,status=s,evidence=e) for g,s,e in gates]
        md(out,"COURSE_REQUIREMENT_MATRIX.md","Course evidence matrix",table(g_rows,["requirement","status","evidence"])+"\n\nTeacher-specific field-by-field mapping requires the actual templates. The template digest review identifies exactly which source and formatted files the student checked.")
        md(out,"FINAL_EVIDENCE_AUDIT.md","Evidence audit",verdict+"\n\n"+table(g_rows,["requirement","status","evidence"]))
        md(out,"OWNER_VERIFICATION.md","Owner verification",
           ("Review recorded by "+review["reviewer"]+" on "+review["review_date"]+".\n\n"+"\n".join("- "+k+": "+str(review[k]) for k in OWNER_FLAGS)+"\n\nRepository: "+(review["repository_url"] or "unverified")+"\n\nCode/evidence revision: "+(review["code_commit"] or "unverified")) if review else "Human confirmation is pending. Check C01, C03 and C09 locally. Compare source and selected route; disclose which metrics and images were available. Record discrepancies. Review publication, formatting, course access and AI use separately.")
        md(out,"READINESS.md","Readiness for offline research","\n\n".join("## "+name+"\n\n"+state+" — "+evidence for name,state,evidence in [
          ("1. Specification","PASS","Frozen study digest "+protocol+". Development and retrospective archive evidence only."),
          ("2. Verification","PARTIAL","Archived reference joins checked; human verifier evidence in OWNER_VERIFICATION.md."),
          ("3. Uncertainty","PARTIAL","NEEDS_HUMAN is an explicit terminal disposition. Probability calibration and semantic escalation correctness are unverified."),
          ("4. Testing","PARTIAL",statements["repeat"]+" "+statements["beh"]),
          ("5. Permissions","PARTIAL","Exact v1.2 code digest verified. Runtime restrictions deny direct model tools; full OS isolation has not been established."),
          ("6. Observability","PASS",statements["results"]+" "+statements["resources"]),
          ("7. Human oversight","PASS" if oversight else "UNVERIFIED","Responsibility and dated sign-off are recorded only in OWNER_VERIFICATION.md."),
          ("8. Reproducibility","PARTIAL","Sealed code and input hashes are available; reproducing source data requires authorized private archives. Verify clean-export tests and code revision.")
        ])+"\n\nResponsible owner: course-project student. Signature and date: "+(review["reviewer"]+" / "+review["review_date"] if review else "pending."))
        md(out,"DATA_POLICY.md","Data policy","Research packets contain reviewed opaque case/route identifiers and normalized counts. Source imagery, masks, evaluator labels, provider credentials, full private logs and local paths stay local. Human review governs any export of research data.")
        md(out,"PERMISSIONS.md","Permissions","Allow local reads of approved records and bounded numeric calculations. Fresh provider calls require the supplied explicit opt-in. Ask before new inference, publication or dependency changes. The model cannot request shell, files, network or MCP actions through this harness.")
        md(out,"LIMITS.md","Limits",statements["limits"]+"\n\nNeither provider-reported cost nor tool counts measure GPU energy. Original eight frames and six scheduled additions represent previously exposed development scenes. The 31-frame historical analysis is separate.")
        md(out,"CHANGELOG.md","Changes since the baseline","Lab 3 used a recorded router. v1.0 introduced the bounded evidence loop; v1.1 separated auth/transport diagnosis; v1.2 verified guarded invocation. The separate extension adds independently reconstructed trajectories, behavioral perturbations and constrained diagnostics.")
        md(out,"PREDICATE_ILP_STATUS.md","Downstream predicates and ILP","The primary runner writes provenance-linked facts into each sealed facts.json. Their semantic_acceptance and eligible_for_verified_predicate_learner flags remain false. The study supplies no independently accepted relational labels, verified Popper revision or held-out safety-rule evaluation. Preserve those original milestones for subsequent work.")
        md(out,"AI_USE_DECLARATION.md","AI use declaration",statements["ai"])
        md(out,"LOG.md","Study progress","Snapshot at frozen study "+protocol+".\n\n"+statements["results"]+"\n\n"+statements["repeat"]+"\n\n"+statements["next"])
        md(out,"FINAL_SUBMISSION_CHECKLIST.md","Submission checklist","Verdict: "+verdict+".\n\nInspect the report and slides against the actual course files, open the local replay, confirm costs, check template-specific fields, finish repository and source checks, and follow the current CodeGrade instructions. Retain the actual submission receipt. No program in this kit submits work.")
        md(out,"START_HERE.md","Review the Lab Report 4 candidate","Verdict: "+verdict+". Open Lab_Report_4_Welch_Candidate.html and Lab4_demo_slides_Candidate.html. Inspect DEMO_EVIDENCE.html and RESULT_FIGURE.html. Follow FINAL_SUBMISSION_CHECKLIST.md. Underlying data or templates may still be unavailable. This directory is for owner review.")
        mapping = []
        for label,folder,name in [("current case evidence",a.tables,"results_by_case.csv"),("denominators and policy totals",a.tables,"results_by_policy.csv"),
            ("reported cost and missing receipts",a.tables,"resource_usage.csv"),("paired outcomes",a.audit,"PAIRWISE_ANALYSIS.csv"),("reliability intervals",a.audit,"RELIABILITY_INTERVALS.csv"),
            ("natural trace audit",a.audit,"AUDIT_SUMMARY.json"),("primary protocol",work,"experiment.lock.json")]:
            mapping.append(dict(claim=label,source=name,sha256=digest(folder/name)))
        for label,path in [("optional reviewed trace classifications",a.audit_return),("behavioral result",a.behavioral/"BEHAVIORAL_SUMMARY.json" if a.behavioral else None),
                           ("rich diagnostic result",a.rich_results/"RICH_SUMMARY.json" if a.rich_results else None),("current tracking receipt",a.n25_status),("owner confirmation",a.owner_review)]:
            if path: mapping.append(dict(claim=label,source="supplied "+label,sha256=digest(path)))
        save_csv(out/"CLAIM_EVIDENCE_MAP.csv",["claim","source","sha256"],mapping)
        put(out/"CANDIDATE_STATUS.json",dict(verdict=verdict,protocol_sha256=protocol,gates=g_rows,owner_review_present=bool(review),
                                             verified_formatted_documents=ready_docs,cli_model=model,python=sys.version.split()[0]))
        write_zip(out/"ME295_Lab4_Supporting_Materials.zip",out,TABLES+AUDIT_CSV+["COMPONENT_IO.csv","CLAIM_EVIDENCE_MAP.csv","RELIABILITY_REPORT.md","BEHAVIORAL_TESTS.md","MAST_STATUS.md","AI_USE_DECLARATION.md","N25_STATUS_REVIEWED.json","RESULT_FIGURE.html","DEMO_EVIDENCE.html"])
        files={p.name:digest(p) for p in sorted(out.iterdir())}
        put(out/"MANIFEST.json",dict(schema_version=1,protocol_sha256=protocol,files=files))
        files["MANIFEST.json"]=digest(out/"MANIFEST.json")
        (out/"SHA256SUMS.txt").write_text("".join(v+"  "+k+"\n" for k,v in sorted(files.items())))
    print("Built",verdict,a.out)


def check(sub):
    root=sub.resolve()
    manifest=load(root/"MANIFEST.json")
    files=manifest["files"]
    actual={p.name for p in root.iterdir()}
    require(actual == set(files)|{"MANIFEST.json","SHA256SUMS.txt"} and actual<=ALLOWED and not any(p.is_symlink() for p in root.iterdir()),"Candidate contains unlisted/missing/replaced files")
    for k,v in files.items():
        require((root/k).is_file() and digest(root/k)==v,"Candidate file changed: "+k)
    hashes=dict(files,**{"MANIFEST.json":digest(root/"MANIFEST.json")})
    require((root/"SHA256SUMS.txt").read_text()=="".join(v+"  "+k+"\n" for k,v in sorted(hashes.items())),"Candidate checksum list mismatch")
    status=load(root/"CANDIDATE_STATUS.json")
    require(status["protocol_sha256"]==manifest["protocol_sha256"],"Status/manifest protocol mismatch")
    print("Candidate files verified. Academic readiness:",status["verdict"])
    return actual


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    s=sub.add_parser("build")
    for k in ("kit","work","tables","audit","out"): s.add_argument("--"+k,type=Path,required=True)
    for k in ("audit-return","templates","rich-results","behavioral","n25-status","owner-review","formatted"):
        s.add_argument("--"+k,type=Path)
    s=sub.add_parser("review-form", help="write a local unsigned owner worksheet bound to the study and optional documents")
    s.add_argument("--work",type=Path,required=True)
    s.add_argument("--out",type=Path,required=True)
    s.add_argument("--report-template",type=Path)
    s.add_argument("--demo-template",type=Path)
    s.add_argument("--formatted",type=Path)
    sub.add_parser("check").add_argument("--submission",type=Path,required=True)
    s=sub.add_parser("package")
    s.add_argument("--submission",type=Path,required=True)
    s.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        if a.cmd=="build": build(a)
        elif a.cmd=="review-form":
            form={k:False for k in OWNER_FLAGS}
            form.update(protocol_sha256=digest(a.work/"experiment.lock.json"),reviewer="",review_date="",repository_url="",code_commit="",templates={},approved_documents={})
            for role,path in (("report",a.report_template),("demo",a.demo_template)):
                if path: form["templates"][role]=digest(path)
            if a.formatted:
                form["approved_documents"]={n:digest(a.formatted/n) for n in FINAL_DOCS}
            with a.out.open("x",encoding="utf-8") as f:
                json.dump(form,f,indent=2,sort_keys=True)
                f.write("\n")
            print("Unsigned local worksheet:",a.out)
        elif a.cmd=="check": check(a.submission)
        else:
            members=check(a.submission)
            write_zip(a.out,a.submission,members)
            print("Local owner-review package:",a.out)
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        p.exit(1,"Candidate assembly stopped: "+str(exc)+"\n")


if __name__=="__main__":
    main()

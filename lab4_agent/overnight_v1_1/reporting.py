"""Offline replay, reviewed endpoints, descriptive statistics and allowlisted return ZIP."""
import csv
import datetime as dt
import hashlib
import html
import io
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

TRIAL_FIELDS = (
    "slot_id cohort case_id group block repeat arm mode execution_status attempted verified disposition "
    "diagnosis authority overall_gate_status correct required_evidence_complete appropriate_abstention "
    "supported_success model_decisions_valid model_calls_attempted model_calls_reserved model_calls_unknown "
    "invalid_json invalid_menu inspections elapsed_s reported_input_tokens reported_output_tokens "
    "reported_cost_usd cost_records cost_coverage failure_category evidence_digest original_checklist_diagnosis"
).split()
SUMMARY_FIELDS = (
    "cohort arm case_id planned attempted verified successes incorrect abstained appropriate_abstentions "
    "technical_failures unrun interrupted integrity_failures strict_rate strict_wilson_low strict_wilson_high "
    "verified_rate verified_wilson_low verified_wilson_high attempted_rate attempted_denominator "
    "calls_reserved known_calls_attempted uncertain_calls invalid_json invalid_menu format_failures_per_returned_call "
    "returned_call_denominator format_failure_trials_per_attempted_trial evidence_complete evidence_rate_verified "
    "mean_inspections_verified mean_reserved_calls_attempted_slot mean_elapsed_s_verified "
    "known_reported_cost_usd cost_records cost_coverage mean_known_cost_per_reported_call "
    "mean_complete_trial_cost_usd complete_trial_cost_denominator all_repeats_success failure_categories"
).split()
PAIR_FIELDS = (
    "cohort case_id contrast scheduled_blocks complete_pairs missing_pairs wins ties losses "
    "paired_mean_difference strict_scheduled_mean_difference equal_case_paired_difference "
    "equal_case_strict_difference"
).split()
MAST_FIELDS = ("slot_id cohort case_id arm evidence_digest failure_category observable_shortcoming "
               "candidate_code candidate_label protection_layer proposed_followup human_review").split()
FAIL_FIELDS = "slot_id cohort case_id arm execution_status failure_category evidence_digest".split()
BUNDLE = {
    "OVERNIGHT_SUMMARY.md", "PLAN.md", "PROTOCOL.json", "AUTHORIZATION.json", "TRIAL_RESULTS.csv",
    "FIXED_BASELINES.csv", "POLICY_SUMMARY.csv", "PER_CASE.csv", "PAIRED_COMPARISONS.csv",
    "FAILURES.csv", "MAST_CANDIDATES.csv", "VERIFICATION.json", "RESOURCE_SUMMARY.json",
    "TRACE_EXAMPLES.json", "REPORT.html", "SOFTWARE_TESTS.txt", "READINESS.md", "LIMITATIONS.md",
}
DIGEST = re.compile(r"[0-9a-f]{64}")
STAMP = re.compile(r"[0-9TZ:.+\-]{16,40}")
MAX_EXPORT = 30_000_000


def digest(content):
    return hashlib.sha256(content).hexdigest()


def csv_bytes(rows, fields):
    stream = io.StringIO(newline="")
    w = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode()


def json_bytes(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def divide(a, b):
    return a / b if b else None


def mean(values):
    vals = [x for x in values if x is not None]
    return statistics.mean(vals) if vals else None


def known_sum(values):
    vals = [x for x in values if x is not None]
    return sum(vals) if vals else None


def wilson(k, n):
    if not n:
        return None, None
    if not 0 <= k <= n:
        raise ValueError("Invalid binomial counts")
    z = 1.959963984540054
    p = k / n
    v = z*z/n
    center = (p + v/2)/(1+v)
    margin = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/(1+v)
    return max(0,center-margin), min(1,center+margin)


def uniform_usage(receipts):
    usages = [r.get("usage", {}) for r in receipts]
    def strict(k):
        return sum(x[k] for x in usages) if all(k in x for x in usages) else None
    costs = [x["cost_usd"] for x in usages if "cost_usd" in x]
    return {"reported_input_tokens": strict("input_tokens"), "reported_output_tokens": strict("output_tokens"),
            "reported_cost_usd": sum(costs) if costs or not usages else None, "cost_records": len(costs),
            "cost_coverage": divide(len(costs), len(usages))}


def ledger_metrics(events):
    reservations = [e for e in events if e["event"] == "reserve"]
    completed = [e for e in events if e["event"] == "complete"]
    receipts = [e["receipt"] for e in completed]
    result = uniform_usage(receipts)
    total = len(reservations)
    result.update(model_calls_reserved=total, model_calls_attempted=len(completed),
                  model_calls_unknown=total-len(completed), cost_coverage=divide(result["cost_records"], total))
    if len(completed) != total:
        result["reported_input_tokens"] = result["reported_output_tokens"] = None
        if not result["cost_records"]:
            result["reported_cost_usd"] = None
    return result


def ledger_binding(events, ledger):
    requests = [e for e in events if e["event"] == "model_request"]
    decisions = [e for e in events if e["event"] == "decision" and e["authority"] == "model"]
    reserved = [e for e in ledger if e["event"] == "reserve"]
    completed = [e for e in ledger if e["event"] == "complete"]
    if len(requests) != len(reserved) or len(requests) != len(completed) or len(requests) != len(decisions):
        raise ValueError("Trial and campaign counts disagree")
    for rq, decision, reservation, completion in zip(requests, decisions, reserved, completed):
        if not (reservation["id"] == completion["id"] == decision["call_id"]
                and rq["packet_sha256"] == reservation["packet_sha256"] == completion["packet_sha256"]
                and decision["receipt"] == completion["receipt"]):
            raise ValueError("Trial and campaign receipts disagree")
        if decision.get("rejected_sha256"):
            answer_hash = decision["rejected_sha256"]
        else:
            answer = decision["index"] if decision.get("index") is not None else decision["decision"]
            answer_hash = digest(json.dumps(answer, ensure_ascii=True, sort_keys=True, separators=(",",":")).encode())
        if answer_hash != completion["answer_sha256"]:
            raise ValueError("Ledger and verified choice hash disagree")


def blank_row(slot, mode, status, ledger):
    row = dict.fromkeys(TRIAL_FIELDS)
    row.update({k:slot[k] for k in ("slot_id","cohort","case_id","group","block","repeat","arm")})
    row.update(mode=mode, execution_status=status, attempted=bool(ledger) or status != "NOT_RUN",
               verified=False, **ledger_metrics(ledger))
    return row


def score(slot, mode, final, events, ref, ledger):
    # Only called after independent replay, artifact checks and ledger reconciliation.
    row = blank_row(slot, mode, "VERIFIED", ledger)
    observed = {e["tool"] for e in events if e["event"]=="feedback" and e["observation"]["status"]=="available"}
    diagnosis = final["diagnosis"]
    failure = final["failure_category"]
    disp = final["final_disposition"]
    correct = (diagnosis if diagnosis else "needs_human") in ref["acceptable_answers"] and failure is None
    complete = set(ref["required_tools"]) <= observed
    success = bool(correct and complete)
    reason = failure
    if reason is None and not success:
        if diagnosis is None:
            reason = "UNSUPPORTED_ABSTENTION" if "needs_human" in ref["acceptable_answers"] else "ABSTAINED"
        else:
            reason = "INCOMPLETE_EVIDENCE" if correct else "INCORRECT_DIAGNOSIS"
    row.update(verified=True, attempted=True, disposition=disp, diagnosis=diagnosis,
               authority=final["authority"], overall_gate_status=final.get("overall_gate_status"),
               correct=correct, required_evidence_complete=complete,
               appropriate_abstention=(diagnosis is None and success), supported_success=success,
               model_decisions_valid=final["valid_model_decisions"], inspections=final["inspections"],
               invalid_json=int(failure=="DECISION_INVALID_JSON"), invalid_menu=int(failure=="INVALID_MENU"),
               elapsed_s=final["elapsed_s"], failure_category=reason, evidence_digest=final["evidence_digest"],
               original_checklist_diagnosis=final.get("original_checklist_diagnosis"),
               execution_status="VERIFIED_FAILURE" if failure else "VERIFIED")
    return row


def summarize_group(rows, cohort, arm, case_id=None):
    n = len(rows)
    att = [r for r in rows if r["attempted"]]
    v = [r for r in rows if r["verified"]]
    k = sum(bool(r["supported_success"]) for r in v)
    reserved = sum(r["model_calls_reserved"] for r in rows)
    tried = sum(r["model_calls_attempted"] for r in rows)
    fj = sum(r["invalid_json"] or 0 for r in v)
    fm = sum(r["invalid_menu"] or 0 for r in v)
    coverage = sum(bool(r["required_evidence_complete"]) for r in v)
    cost = known_sum(r["reported_cost_usd"] for r in rows if r["cost_records"])
    cost_n = sum(r["cost_records"] for r in rows)
    complete_costs = [r["reported_cost_usd"] for r in v if r["cost_records"] == r["model_calls_reserved"]]
    lo, hi = wilson(k,n)
    vlo, vhi = wilson(k,len(v))
    format_n = sum(r["model_calls_attempted"] for r in v)
    return dict(cohort=cohort, arm=arm, case_id=case_id, planned=n, attempted=len(att), verified=len(v),
        successes=k, incorrect=sum(r["failure_category"]=="INCORRECT_DIAGNOSIS" for r in v),
        abstained=sum(r["disposition"]=="NEEDS_HUMAN" and r["execution_status"]=="VERIFIED" for r in v),
        appropriate_abstentions=sum(r["appropriate_abstention"] for r in v),
        technical_failures=sum(r["execution_status"]=="VERIFIED_FAILURE" for r in v),
        unrun=sum(r["execution_status"]=="NOT_RUN" for r in rows),
        interrupted=sum(r["execution_status"]=="INTERRUPTED" for r in rows),
        integrity_failures=sum(r["execution_status"]=="INTEGRITY_FAILURE" for r in rows),
        strict_rate=divide(k,n), strict_wilson_low=lo, strict_wilson_high=hi, verified_rate=divide(k,len(v)),
        verified_wilson_low=vlo, verified_wilson_high=vhi, attempted_rate=divide(k,len(att)),
        attempted_denominator=len(att), calls_reserved=reserved, known_calls_attempted=tried,
        uncertain_calls=reserved-tried, invalid_json=fj, invalid_menu=fm, returned_call_denominator=format_n,
        format_failures_per_returned_call=divide(fj+fm,format_n),
        format_failure_trials_per_attempted_trial=divide(fj+fm,len(att)), evidence_complete=coverage,
        evidence_rate_verified=divide(coverage,len(v)), mean_inspections_verified=mean(r["inspections"] for r in v),
        mean_reserved_calls_attempted_slot=mean(r["model_calls_reserved"] for r in att),
        mean_elapsed_s_verified=mean(r["elapsed_s"] for r in v), known_reported_cost_usd=cost, cost_records=cost_n,
        cost_coverage=divide(cost_n,reserved), mean_known_cost_per_reported_call=divide(cost,cost_n),
        mean_complete_trial_cost_usd=mean(complete_costs), complete_trial_cost_denominator=len(complete_costs),
        all_repeats_success=(k==n) if n else None,
        failure_categories="|".join(f"{s}={v}" for s,v in sorted(Counter(
            r["failure_category"] for r in rows if r["failure_category"]).items())))


def grouped(rows, by):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in by)].append(row)
    return groups


def paired(rows, baselines):
    """Missing outcomes count as zero only in the separately named strict estimand."""
    fixed = {(r["cohort"],r["case_id"]):r for r in baselines}
    products = []
    contrasts = {"B-A":{"B":1,"A":-1}, "D-C":{"D":1,"C":-1}, "C-A":{"C":1,"A":-1},
                 "D-B":{"D":1,"B":-1}, "D-F":{"D":1,"F":-1}, "(D-C)-(B-A)":{"D":1,"C":-1,"B":-1,"A":1}}
    for (cohort,), cohortrows in sorted(grouped(rows,["cohort"]).items()):
        for name, weights in contrasts.items():
            samples = defaultdict(list)
            for (case,block), rs in grouped(cohortrows,["case_id","block"]).items():
                byarm = {r["arm"]:r for r in rs}
                byarm["F"] = fixed.get((cohort,case))
                required = [byarm.get(a) for a in weights]
                if any(r is None for r in required):
                    raise ValueError("Incomplete frozen comparison design")
                diff = sum(weights[a]*int(bool(byarm[a]["supported_success"])) for a in weights)
                samples[case].append((diff, all(r["verified"] for r in required)))
            def project(case, samples):
                diffs = [d for d,ok in samples if ok]
                return dict(cohort=cohort,case_id=case,contrast=name,scheduled_blocks=len(samples),
                    complete_pairs=len(diffs),missing_pairs=len(samples)-len(diffs),
                    wins=sum(x>0 for x in diffs),ties=diffs.count(0),losses=sum(x<0 for x in diffs),
                    paired_mean_difference=mean(diffs), strict_scheduled_mean_difference=mean(d for d,_ in samples))
            details = [project(cid,ss) for cid,ss in sorted(samples.items())]
            summary = project(None, [v for ss in samples.values() for v in ss])
            summary["equal_case_paired_difference"] = mean(r["paired_mean_difference"] for r in details)
            summary["equal_case_strict_difference"] = mean(r["strict_scheduled_mean_difference"] for r in details)
            products.extend([summary]+details)
    return products


def candidate_rows(rows):
    out = []
    for r in rows:
        reason = r["failure_category"]
        if not reason or not r["verified"]:
            continue
        classifications = {
            "INCORRECT_DIAGNOSIS": ("Final selection differs from the frozen private reference.", "3.3",
                                    "Incorrect verification", "Independent offline scoring", "Inspect the final evidence-to-label mapping."),
            "INCOMPLETE_EVIDENCE": ("Diagnosis matches the target with required inspections absent.", "3.2",
                                    "No or incomplete verification", "Required-evidence endpoint", "Check whether the choice menu admitted early finalization."),
            "INVALID_MENU": ("Returned decision was outside the current legal menu.", "1.1", "Disobey task specification",
                             "Bounded decoder", "Inspect the frozen choice mapping and encoding."),
            "DECISION_INVALID_JSON": ("Adapter classified the response as invalid JSON.", "1.1", "Disobey task specification",
                                      "Adapter parser", "Compare failure rates across output encodings."),
            "ABSTAINED": ("Agent escalated on an answerable case.", None,None,"Fail-closed escalation",
                          "Review inspected evidence before attributing a cause."),
            "UNSUPPORTED_ABSTENTION": ("Escalation lacked required supporting evidence.",None,None,"Independent offline scoring",
                                       "Check which inspections preceded the escalation."),
        }
        short, code, label, guard, action = classifications.get(reason, (
            "Verified trace contains a technical failure.",None,None,"Runner or controller",
            "Review the classified receipt and budget coverage locally."))
        out.append(dict(slot_id=r["slot_id"],cohort=r["cohort"],case_id=r["case_id"],arm=r["arm"],
                        evidence_digest=r["evidence_digest"],failure_category=reason,observable_shortcoming=short,
                        candidate_code=code,candidate_label=label,protection_layer=guard,proposed_followup=action,
                        human_review="PENDING"))
    return out


def observation_projection(observation):
    # Select only typed and independently reconstructed scientific counters.
    numeric = ("first_index","last_index","cutoff_pts_s","scheduled_frames","saved_frames",
               "saved_off_prompt","off_prompt_with_visible","off_prompt_with_active")
    out = {k:observation[k] for k in numeric if k in observation and type(observation[k]) in (int,float)}
    enums = {"scope":("historical_Q1","saved_window","technical_window","historical_restart",
                       "historical_remove","restart_probe_reported_steps"),
             "gate_receipt_status":("PASS","FAIL","BLOCKED","UNVERIFIED"),"status":("available","unavailable"),
             "reason":("boundary_reproduction","other","unreported","none","unknown"),
             "transaction_commit":("unknown",), "physical_identity":("unreviewed",),"commit_verification":("unknown",)}
    for k, allowed in enums.items():
        if observation.get(k) in allowed:
            out[k] = observation[k]
    for key, fields in {
        "measurements":("capacity",),
        "frames":("frame","pts_s","prompt_or_refresh","visible_count","active_registration_count"),
        "rows":("probe_index","pts_s","seed_ids_reported","source_frame_index","visible_ids_reported"),
    }.items():
        if key not in observation:
            continue
        selected = []
        for item in observation[key]:
            vals = {k:item[k] for k in fields if type(item.get(k)) in (float,int,bool)}
            if key=="measurements" and item.get("status") in ("PASS","FAIL","BLOCKED"):
                vals["status"] = item["status"]
            selected.append(vals)
        out[key] = selected
    return out


def trace_projection(row, events):
    steps = []
    for ev in events:
        kind = ev["event"]
        ent = {"event":kind,"seq":ev["seq"]}
        if kind in ("initial","feedback"):
            ent["observation"] = observation_projection(ev["observation"])
            if ev.get("tool"):
                ent["tool"] = ev["tool"]
            if ev.get("observation_sha256"):
                ent["observation_sha256"] = ev["observation_sha256"]
        elif kind=="model_request":
            packet = ev["packet"]
            ent.update(packet_sha256=ev["packet_sha256"],case=packet["case"],
                       choices=packet["choices"],remaining_inspections=packet["remaining_inspections"],
                       remaining_model_decisions=packet["remaining_model_decisions_including_this_one"],
                       initial=observation_projection(packet["initial"]),
                       observations={k:observation_projection(v) for k,v in packet["observations"].items()})
        elif kind=="decision":
            ent.update({k:ev[k] for k in ("authority","valid","decision","index","failure_category") if k in ev})
        elif kind=="inspection_request":
            ent["tool"] = ev["tool"]
        else:
            continue
        steps.append(ent)
    return {"slot_id":row["slot_id"],"case_id":row["case_id"],"arm":row["arm"],"cohort":row["cohort"],
            "verified":row["verified"], "mode":row["mode"],"supported_success":row["supported_success"],
            "disposition":row["disposition"],"overall_gate_status":row["overall_gate_status"],
            "authority":row["authority"],"evidence_digest":row["evidence_digest"],"steps":steps}


def examples(rows, traces, refs):
    selected = {}
    def add(name, r):
        if name not in selected:
            selected[name] = trace_projection(r, traces[r["slot_id"]]) if r else None
    for r in rows:
        if not r["verified"]:
            continue
        if r["cohort"]=="real" and r["supported_success"]:
            add("first_real_supported_"+r["arm"],r)
        if r["failure_category"]:
            add("first_failure_"+r["failure_category"],r)
        if r["cohort"]=="synthetic" and "needs_human" in refs[r["case_id"]]["acceptable_answers"]:
            add("first_unresolved_control",r)
    for tag in ["first_real_supported_"+a for a in "ABCD"]+["first_unresolved_control"]:
        add(tag,None)
    return selected


def test_projection(path):
    # Test runners may emit private paths. Export numeric unittest outcomes only.
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        return "No local test-count record available.\n"
    content = path.read_text(errors="replace")
    matches = re.findall(r"^Ran (\d{1,6}) tests? in [0-9.]+s?\n\s*(OK|FAILED)",content,re.M)
    return ("".join("Unittest group %d. %s tests. %s.\n" % (i,n,status) for i,(n,status) in enumerate(matches,1))
            or "No parseable unittest totals in the local test log.\n")


def public_protocol(protocol, run, protocol_hash):
    out = {"protocol_sha256":protocol_hash}
    for k,options in {"profile":{"full","reduced","core"},"model":{"claude-opus-5-5"},"mode":{"mock","fresh"}}.items():
        if protocol.get(k) in options:
            out[k]=protocol[k]
    for k in ("seed","max_calls","schema_version"):
        if type(protocol.get(k)) is int:
            out[k]=protocol[k]
    hashes = {}
    def gather(mapping, prefix="", depth=0):
        for name,value in mapping.items():
            if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",name):
                continue
            if isinstance(value,str) and DIGEST.fullmatch(value):
                hashes[prefix+name]=value
            elif isinstance(value,dict) and depth<2:
                gather(value,prefix+name+".",depth+1)
    gather({k:protocol[k] for k in ("adapter_sha256","runner_sha256","registry_sha256","reference_sha256",
            "schedule_sha256","code_sha256","code_hashes","source_sha256","prompt_sha256","manifest_sha256",
            "original_protocol_sha256","files","transport") if k in protocol})
    cli = protocol.get("cli_version")
    if isinstance(cli,str) and re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,5}( \(Claude Code\))?",cli):
        out["claude_cli"]=cli
    gate=run/"qualification"/"PASS.json"
    if gate.is_file() and not gate.is_symlink() and gate.stat().st_size < 8192:
        value=json.loads(gate.read_bytes())
        if value.get("protocol_sha256")!=protocol_hash:
            raise ValueError("Qualification and protocol binding differ")
        version=value.get("cli_version")
        if isinstance(version,str) and (version=="MOCK" or re.fullmatch(r"\d{1,3}\.\d{1,3}\.\d{1,5}( \(Claude Code\))?",version)):
            out["claude_cli"]=version
        for k in ("binary_sha256","probe_sha256"):
            if DIGEST.fullmatch(str(value.get(k,""))):
                hashes["qualification."+k]=value[k]
    for k in ("original_prompt_sha256","source_reference_sha256","source_lock_sha256","runtime_manifest_sha256"):
        if DIGEST.fullmatch(str(protocol.get(k,""))):
            hashes[k]=protocol[k]
    out["checksums"]=hashes
    return out


def public_auth(run):
    p = run/"authorization.json"
    if not p.exists():
        return {"record":"absent"}
    if p.is_symlink() or p.stat().st_size>32768:
        raise ValueError("Authorization record size/type")
    raw = json.loads(p.read_bytes())
    out = {"record":"present"}
    for key in ("max_total_model_calls","max_reported_usd","max_hours"):
        value=raw.get(key)
        if value is None or (type(value) in (int,float) and math.isfinite(value) and value >= 0):
            out[key] = value
        else:
            raise ValueError("Invalid authorization limit")
    for key in ("started_utc","deadline_utc"):
        if STAMP.fullmatch(str(raw.get(key,""))):
            out[key] = raw[key]
    if DIGEST.fullmatch(str(raw.get("protocol_sha256",""))):
        out["protocol_sha256"] = raw["protocol_sha256"]
    return out


LIMITATIONS = """# Interpretation

This post-Lab-4 experiment reuses five owner-reviewed development cases from three historical diagnostic question types. Repetition measures run-to-run reliability on this fixed set. The synthetic cohort exercises designed edge cases. Its scores are reported separately.

The endpoint requires an accepted disposition, all required observations, and a replayed trace. A planned unresolved fixture can earn an evidence-backed abstention. A fail-closed invalid response is a technical failure. Unattempted and interrupted slots contribute zero supported successes to the strict scheduled rate. Their individual scientific scores are missing.

The tables show descriptive Wilson 95% intervals. Within-case repetition and nonrandom missingness limit inferential interpretation. Paired effects compare the same case and repeat; four-way complete blocks support the interaction. Rates are proportions. Reused fixed results are counted once per case in FIXED_BASELINES.csv. A and B may use three decisions, C and D two. Every arm can inspect at most twice. Resource totals are historical reported usage with explicit coverage. A reservation without a receipt may have incurred a charge.

Archive evidence supports conclusions about reported measurements on archived frames. Physical identity, tracking accuracy, GPU savings, deployment safety, ILP performance and general performance on industrial scenes require different evidence. Original Lab 4 observations remain a separate study. Human review of new MAST candidates is pending.
"""


def summary_text(v, sums, fixed, contrasts, resources):
    mode = "OFFLINE MOCK REHEARSAL" if v["mode"]=="mock" else "Fresh campaign"
    lines = ["# Overnight ablation", "",f"**{mode} · {v['status']}**","",
             f"{v['verified']} of {v['scheduled']} planned research slots have verified traces. "
             f"{v['attempted']} slots started and {v['successful']} earned a supported outcome.",
             "",f"Protocol SHA-256 `{v['protocol_sha256']}`. Model pin `claude-opus-5-5`.",""]
    proof=v["provenance"]
    lines += [f"Guarded qualification {proof['qualification']}. Four-arm pilot {proof['pilot']}. "
              f"Recorded CLI {proof.get('claude_cli_version','unavailable')}.",""]
    if proof["latest_historical_stop"]:
        stop=proof["latest_historical_stop"]
        lines += [f"The last recorded stop was {stop['code']} at {stop['utc']}. "
                  "Completion counts above include any later resume.",""]
    if v["mode"]=="mock":
        lines += ["All decisions in this rehearsal were produced by a test double. Exclude these measurements from experimental conclusions.",""]
    for cohort,heading in (("real","Archived cases"),("synthetic","Designed stress controls")):
        ss=[s for s in sums if s["cohort"]==cohort]
        if not ss:
            continue
        fr=[r for r in fixed if r["cohort"]==cohort]
        lines += ["## "+heading,"","|Arm|Planned|Verified|Supported|Format failures|Valid abstentions|Mean inspections¹|",
                  "|---|---:|---:|---:|---:|---:|---:|"]
        for s in ss:
            m=s["mean_inspections_verified"]
            lines += [f"|{s['arm']}|{s['planned']}|{s['verified']}|{s['successes']}|"
                      f"{s['invalid_json']+s['invalid_menu']}|{s['abstained']}|{m:.2f}|" if m is not None else
                      f"|{s['arm']}|{s['planned']}|0|0|0|0|—|"]
        lines += ["","¹Among verified slots. Arms A and B let the model finalize. Arms C and D let code finalize. "
                  "A and C use action objects. B and D use menu indices.","",
                  f"The fixed checklist earned {sum(bool(r['supported_success']) for r in fr)}/{len(fr)} "
                  f"supported outcomes on distinct cases and used {sum(r['inspections'] or 0 for r in fr)} inspections.",""]
        if cohort=="synthetic":
            disagreements=[r for r in fr if r["verified"] and r["original_checklist_diagnosis"]!=r["diagnosis"]]
            lines += [f"The original checklist and ambiguity-aware checklist produced different terminal diagnoses on "
                      f"{len(disagreements)} synthetic cases. See the original-checklist diagnosis column in FIXED_BASELINES.csv.",""]
        pairs = [p for p in contrasts if p["cohort"]==cohort and p["case_id"] is None]
        lines += ["|Contrast|Comparable blocks|Wins / ties / losses|Missing|Mean matched difference|",
                  "|---|---:|---|---:|---:|"]
        for p in pairs:
            value=p["paired_mean_difference"]
            amount="—" if value is None else f"{value:+.3f}"
            lines.append(f"|{p['contrast']}|{p['complete_pairs']}|{p['wins']} / {p['ties']} / {p['losses']}|"
                         f"{p['missing_pairs']}|{amount}|")
        direct=next(p for p in pairs if p["contrast"]=="D-F")
        lines += [""]
        if not direct["complete_pairs"]:
            lines += ["There are no verified matched D–F comparisons yet. The planning question remains open.",""]
        else:
            d = direct["paired_mean_difference"]
            finding = ("higher than" if d>0 else "lower than" if d<0 else "equal to")
            lines += [f"Across {direct['complete_pairs']} matched blocks, indexed hybrid supported success was {finding} "
                      f"the fixed checklist ({d:+.3f} mean difference). "
                      "Retaining a planning model would require an endpoint or inspection benefit that justifies its observed calls and failures.",""]
    resource = resources["all"]
    lines += ["## Resources and failure review","",
              f"Including probes, {resource['model_calls_reserved']} calls were reserved and "
              f"{resource['model_calls_unknown']} have uncertain execution. "
              f"{resource['cost_records']} reservations have reported costs. "
              f"Known reported subtotal (USD) is {resource['reported_cost_usd']!s}.".replace("None","unavailable"),"",
              "Use PER_CASE.csv for all-repeat success, POLICY_SUMMARY.csv for denominator-specific rates, "
              "PAIRED_COMPARISONS.csv for equal-case and strict effects, and FAILURES.csv for individual slots. "
              "REPORT.html shows audited component inputs and outputs from the predeclared trace selection.","",
              LIMITATIONS.strip()]
    return "\n".join(lines)+"\n"


def report_html(v, sums, pairs, snippets):
    esc = lambda x: html.escape(str(x))
    page = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
            '<title>ME295 overnight evidence</title><style>body{font:16px/1.5 system-ui,sans-serif;color:#172d42;max-width:70rem;margin:2.5rem auto;padding:0 1rem}h1,h2{line-height:1.2}table{border-collapse:collapse}th,td{padding:.35rem .7rem;text-align:left;border-bottom:1px solid #cad4de}pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:1rem;background:#eff4f8}details{margin:.6rem 0}summary{cursor:pointer}code{overflow-wrap:anywhere}</style>',
            '<main><h1>Overnight evidence review</h1>',
            f'<p><b>{esc(v["mode"])} · {esc(v["status"])}</b>. {v["verified"]}/{v["scheduled"]} verified slots. '
            f'{v["successful"]} supported outcomes. Protocol <code>{esc(v["protocol_sha256"])}</code>.</p>']
    if v["mode"]=="mock":
        page.append('<p><b>Offline test decisions. Exclude this rehearsal from scientific results.</b></p>')
    for cohort, title in (("real","Archived cases"),("synthetic","Synthetic stress controls")):
        cs = [s for s in sums if s["cohort"]==cohort]
        if not cs:
            continue
        page += [f'<h2>{title}</h2><table><thead><tr><th>Arm</th><th>Verified / planned</th><th>Supported</th><th>Format failures</th><th>Valid abstentions</th><th>Known cost coverage</th></tr></thead><tbody>']
        for s in cs:
            page.append(f"<tr><td>{s['arm']}</td><td>{s['verified']} / {s['planned']}</td><td>{s['successes']}</td>"
                        f"<td>{s['invalid_json']+s['invalid_menu']}</td><td>{s['abstained']}</td>"
                        f"<td>{s['cost_records']} / {s['calls_reserved']} calls</td></tr>")
        page.append("</tbody></table>")
        cmp = next(p for p in pairs if p["contrast"]=="D-F" and p["case_id"] is None and p["cohort"]==cohort)
        page.append(f"<p>Indexed hybrid against the fixed checklist. {cmp['wins']} wins, {cmp['ties']} ties, "
                    f"{cmp['losses']} losses and {cmp['missing_pairs']} missing pairs.</p>")
    page.append("<h2>Replay-verified examples</h2><p>Each menu and inspection can be expanded. The selected examples follow frozen schedule order. Frame identities and source lists stay local.</p>")
    for name, snippet in snippets.items():
        page.append(f"<details><summary>{esc(name.replace('_',' '))}</summary>")
        if snippet is None:
            page.append("<p>No verified example is available.</p>")
        else:
            page.append(f"<p>Slot {esc(snippet['slot_id'])}. {esc(snippet['disposition'])}, authority {esc(snippet['authority'])}. "
                        f"Independent supported endpoint {esc(snippet['supported_success'])}.</p>")
            for step in snippet["steps"]:
                page.append(f"<details><summary>{step['seq']} · {esc(step['event'])}</summary><pre>"
                            +esc(json.dumps(step,indent=2,sort_keys=True))+"</pre></details>")
        page.append("</details>")
    page.append("<h2>Scope</h2><p>Independent verification checks the trace, menu, model-to-tool linkage, observed evidence and frozen private reference. "
                "A/B use a model final decision and C/D use the evidence-gated finalizer. The CSV tables contain complete denominators and effect sizes. "
                "The design measures performance on five repeated development cases and a separate set of artificial controls. "
                "These observations alone cannot establish deployment safety or physical tracking accuracy.</p></main></html>")
    return "\n".join(page).encode()


def run_provenance(run, ph, ledger, schedule, protocol):
    import campaign
    import policy
    codes={"AUTH","QUALIFICATION","SMOKE","CALL_LIMIT","TIME_LIMIT","COST_LIMIT","COST_UNKNOWN",
           "TRANSPORT","INTERRUPT","INTEGRITY_OR_SETUP","STORAGE"}
    provenance = {"qualification":"NOT_RECORDED","pilot":"NOT_RECORDED","latest_historical_stop":None}
    q=run/"qualification"/"PASS.json"
    researched={e["slot_id"] for e in ledger if not e["slot_id"].startswith("PROBE")}
    if q.exists():
        env=campaign.js(q)
        if (env.get("protocol_sha256") != ph or env.get("mode") != protocol["mode"]
                or env.get("model") != protocol["model"]
                or env.get("probe_sha256") != campaign.sha(campaign.canon(policy.probe_packets()))
                or not DIGEST.fullmatch(str(env.get("binary_sha256","")))):
            raise ValueError("Qualification binding mismatch")
        campaign.check_qualification(run,env)
        for event,(_,expected) in zip([e for e in ledger if e["event"]=="complete"][:2],policy.probe_packets()):
            if event["answer_sha256"] != campaign.sha(campaign.canon(expected)):
                raise ValueError("Qualification answer digest differs")
        version=env.get("cli_version")
        version_ok=(version=="MOCK" and protocol["mode"]=="mock") or (
            isinstance(version,str) and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?: \(Claude Code\))?",version))
        provenance.update(qualification="PASS",claude_cli_version=version if version_ok else "version recorded locally",
                          cli_binary_sha256=env["binary_sha256"],qualification_packets_sha256=env["probe_sha256"])
    elif researched and protocol["mode"]=="fresh":
        raise ValueError("Fresh calls lack guarded qualification")
    pilot=run/"qualification"/"CAMPAIGN_SMOKE.json"
    if pilot.exists():
        val=campaign.js(pilot)
        first=[s["slot_id"] for s in schedule[:4]]
        expected_hashes=[e["hash"] for e in ledger if e["slot_id"] in first and e["event"]=="complete"]
        if (val.get("protocol_sha256")!=ph or val.get("slots")!=first or val.get("verified")!=4
                or val.get("feedback") is not True or not expected_hashes
                or val.get("ledger_head")!=expected_hashes[-1]
                or not DIGEST.fullmatch(str(val.get("archive_sha256","")))):
            raise ValueError("Pilot and campaign binding differ")
        provenance.update(pilot="PASS",pilot_slots=first,pilot_archive_sha256=val["archive_sha256"],
                          pilot_ledger_head=val["ledger_head"])
    elif protocol["mode"]=="fresh" and researched-{s["slot_id"] for s in schedule[:4]}:
        raise ValueError("Fresh calls beyond first block lack pilot evidence")
    stops=run/"stops"
    if stops.exists():
        if stops.is_symlink() or not stops.is_dir():
            raise ValueError("Invalid stop record directory")
        latest=None
        for entry in stops.glob("*.json"):
            rec=campaign.js(entry)
            if (rec.get("protocol_sha256")!=ph or rec.get("code") not in codes or
                    not isinstance(rec.get("utc"),str) or not STAMP.fullmatch(rec["utc"])):
                raise ValueError("Invalid stop record")
            when=dt.datetime.fromisoformat(rec["utc"].replace("Z","+00:00"))
            if when.tzinfo is None:
                raise ValueError("Stop timestamp lacks UTC offset")
            if latest is None or latest[0]<when:
                latest=(when,rec)
        if latest:
            provenance["latest_historical_stop"]={k:latest[1][k] for k in ("code","utc")}
    return provenance


def _outputs(run):
    import campaign
    import plan
    import policy
    protocol, schedule, cases = plan.load(run)
    ph = campaign.digest_protocol(run)
    dr = plan.dr_for(run)
    refs = plan.references(run)
    data = {cid:plan.case_data(run,c) for cid,c in cases.items()}
    ledger = campaign.read_ledger(run)
    allowed = {s["slot_id"] for s in schedule} | {"PROBE1","PROBE2"}
    if any(e["slot_id"] not in allowed for e in ledger):
        raise ValueError("Unscheduled ledger slot")
    if any((e["receipt"].get("mock") is True) != (protocol["mode"]=="mock") for e in ledger if e["event"]=="complete"):
        raise ValueError("Mixed transport modes")
    ledger_by_slot = defaultdict(list)
    for e in ledger:
        ledger_by_slot[e["slot_id"]].append(e)
    traces = {}
    verify_errors = []
    def audit(slot, path, mode):
        calls = ledger_by_slot[slot["slot_id"]]
        case = cases[slot["case_id"]]
        if not path.exists() and not calls:
            return blank_row(slot,mode,"NOT_RUN",[])
        row = blank_row(slot,mode,"INTERRUPTED",calls)
        row["failure_category"]="INTERRUPTED"
        try:
            if path.is_symlink() or path.resolve() != path or not path.is_dir() or any(
                    p.is_symlink() for p in path.iterdir()):
                raise ValueError("Unsafe trial directory")
            if not (path/"seal.json").exists():
                return row
            final, events = policy.verify_trial(path,slot,case,data[case["id"]],dr,ph,mode=mode)
            ledger_binding(events, calls)
            result = score(slot,mode,final,events,refs[case["id"]],calls)
            traces[slot["slot_id"]] = events
            return result
        except (ValueError,TypeError,KeyError,OSError,IndexError,AssertionError) as err:
            row["failure_category"] = row["execution_status"] = "INTEGRITY_FAILURE"
            verify_errors.append({"slot_id":slot["slot_id"],"check":"trial replay, seal or ledger binding",
                                  "class":type(err).__name__})
            return row
    rows = [audit(s,run/"trials"/s["slot_id"],protocol["mode"]) for s in schedule]
    fixed = [audit(campaign.baseline_slot(c),campaign.baseline_dir(run,c),"fixed") for c in cases.values()]
    sums = [summarize_group(rs,*key) for key,rs in sorted(grouped(rows,["cohort","arm"]).items())]
    strat = [summarize_group(rs,*key) for key,rs in sorted(grouped(rows,["cohort","arm","case_id"]).items())]
    pairs = paired(rows,fixed)
    snippets = examples(rows,traces,refs)
    resources = {"all":ledger_metrics(ledger), "qualification":ledger_metrics([e for e in ledger if e["slot_id"].startswith("PROBE")]),
                 "research":ledger_metrics([e for e in ledger if not e["slot_id"].startswith("PROBE")])}
    complete = all(r["verified"] for r in rows+fixed)
    status = "BLOCKED" if verify_errors else "COMPLETE" if complete else "PARTIAL"
    v = {"status":status, "mode":protocol["mode"], "protocol_sha256":ph, "scheduled":len(rows),
         "attempted":sum(r["attempted"] for r in rows),"verified":sum(r["verified"] for r in rows),
         "successful":sum(bool(r["supported_success"]) for r in rows),"integrity_failures":len(verify_errors),
         "baselines_verified":sum(r["verified"] for r in fixed),
         "baselines_successful":sum(bool(r["supported_success"]) for r in fixed),"failures":verify_errors,
         "review":"Independent local replay and private-reference comparison. Human MAST review pending."}
    v["provenance"]=run_provenance(run,ph,ledger,schedule,protocol)
    audit=v["provenance"]
    meta = public_protocol(protocol,run,ph)
    auth = public_auth(run)
    plans = [f"# Frozen {protocol['profile']} plan","",
             f"Seed {protocol['seed']}. Model {protocol['model']}. Frozen protocol `{ph}`.","",
             f"{len(rows)} research slots across {len(rows)//4} four-arm blocks, plus two qualification probes. "
             f"The profile permits at most {protocol['max_calls']} reserved invocations inclusive of both probes. "
             "A and B can use three model decisions per trial. C and D can use two. Every trial can inspect twice.",
             "",f"The schedule includes {sum(r['cohort']=='real' for r in rows)} archived slots and "
             f"{sum(r['cohort']=='synthetic' for r in rows)} synthetic slots. Fixed baselines cover {len(fixed)} distinct cases.","",
             "TRIAL_RESULTS.csv preserves the sealed slot order. A complete plan uses every row, including negative outcomes.","",
             "Encoding comparisons are B−A and D−C. Finalization comparisons are C−A and D−B. D−F compares indexed "
             "hybrid against the checklist. The four-arm interaction is descriptive. The endpoint requires verified "
             "evidence and an independently accepted final disposition."]
    readiness=(f"# Readiness and review\n\nSnapshot status {status}. "
        f"The verifier replayed {v['verified']} research traces and {v['baselines_verified']} fixed traces. "
        f"{v['integrity_failures']} slots failed integrity checks.\n\n"
        "Review the trial and comparison tables, example traces and cost coverage before using any result in the report. "
        "An invalid model response is retained as a technical failure. Uncertain reservations are retained in the cumulative budget. "
        "Partial snapshots and offline rehearsals are labeled throughout.\n")
    recent=audit["latest_historical_stop"]
    readiness += ("\nGuarded qualification " + audit["qualification"] + ". Four-arm pilot " + audit["pilot"]
                  + ". CLI " + audit.get("claude_cli_version","unrecorded") + ".\n")
    if recent:
        readiness += f"\nLast recorded stop was {recent['code']} at {recent['utc']}. A later resume may have completed.\n"
    if rows:
        first = cases[schedule[0]["case_id"]]
        msg = dr.packet(first,data[first["id"]],{},2,3)
        approved = {"case":msg["case"],"question":msg["question"],"initial":observation_projection(msg["initial"]),
                    "choices":msg["choices"],"remaining_inspections":2,"remaining_model_decisions_including_this_one":3}
        plans += ["", "## Approved initial A input example", "", "```json",json.dumps(approved,indent=2),"```"]
    return {
        "TRIAL_RESULTS.csv":csv_bytes(rows,TRIAL_FIELDS), "FIXED_BASELINES.csv":csv_bytes(fixed,TRIAL_FIELDS),
        "POLICY_SUMMARY.csv":csv_bytes(sums,SUMMARY_FIELDS),"PER_CASE.csv":csv_bytes(strat,SUMMARY_FIELDS),
        "PAIRED_COMPARISONS.csv":csv_bytes(pairs,PAIR_FIELDS),
        "FAILURES.csv":csv_bytes([r for r in rows+fixed if r["failure_category"]],FAIL_FIELDS),
        "MAST_CANDIDATES.csv":csv_bytes(candidate_rows(rows),MAST_FIELDS), "TRACE_EXAMPLES.json":json_bytes(snippets),
        "OVERNIGHT_SUMMARY.md":summary_text(v,sums,fixed,pairs,resources).encode(),
        "VERIFICATION.json":json_bytes(v), "AUTHORIZATION.json":json_bytes(auth),"PROTOCOL.json":json_bytes(meta),
        "RESOURCE_SUMMARY.json":json_bytes(resources), "REPORT.html":report_html(v,sums,pairs,snippets),
        "LIMITATIONS.md":LIMITATIONS.encode(),"READINESS.md":readiness.encode(),"PLAN.md":("\n".join(plans)+"\n").encode(),
        "SOFTWARE_TESTS.txt":test_projection(run/"TEST_RESULTS.txt").encode()
    }


def _blocked(err):
    # Source/ledger validation failed. Do not re-interpret the same untrusted bundle to estimate denominators.
    v = dict(status="BLOCKED",mode="unavailable",scheduled=None,attempted=None,verified=None,successful=None,
             integrity_failures=1,baselines_verified=None,baselines_successful=None,
             blocked_check="Campaign inputs, frozen design, ledger integrity or result projection",
             error_class=type(err).__name__)
    msg = ("# Blocked overnight export\n\nSource, plan, implementation or ledger verification failed before a complete "
           "scientific export could be trusted. Preserve the run directory. Use the local status command and inspect the "
           "original freeze and receipts. This ZIP contains a bounded integrity notice. Counts and rates are unavailable.\n")
    return {"OVERNIGHT_SUMMARY.md":msg.encode(),"VERIFICATION.json":json_bytes(v)}


def _privacy_check(files):
    # All members are generated from verified public schemas. Reject unexpected files and path/secret markers defensively.
    allowed = set(files) == BUNDLE or set(files) == {"OVERNIGHT_SUMMARY.md","VERIFICATION.json"}
    if not allowed:
        raise ValueError("Return file list mismatch")
    for name, content in files.items():
        if not isinstance(content,bytes) or len(content)>MAX_EXPORT:
            raise ValueError("Return size/type mismatch")
        if re.search(rb"(?:/Users/|/home/|/workspace/|/private/var/|ANTHROPIC_API_KEY|CLAUDE_CODE_OAUTH_TOKEN|"
                     rb"sk-ant-[A-Za-z0-9_-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|file://|\x00)",content):
            raise ValueError("Unapproved identifier in return content")
    return files


def check_archive(path):
    """Reopen distributed bytes and validate the exact members, checksums and denominators."""
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        names=[i.filename for i in infos]
        if len(names)!=len(set(names)) or "SHA256SUMS.txt" not in names or set(names)-BUNDLE-{"SHA256SUMS.txt"}:
            raise ValueError("Unsafe or duplicate archive member")
        if sum(i.file_size for i in infos)>MAX_EXPORT or any(i.is_dir() or i.flag_bits&1 for i in infos):
            raise ValueError("Unsupported archive sizes or flags")
        files={n:z.read(n) for n in names if n!="SHA256SUMS.txt"}
        _privacy_check(files)
        if z.read("SHA256SUMS.txt") != _manifest(files):
            raise ValueError("Archive manifest mismatch")
        v=json.loads(files["VERIFICATION.json"])
        if "TRIAL_RESULTS.csv" in files:
            rows=list(csv.DictReader(io.StringIO(files["TRIAL_RESULTS.csv"].decode())))
            baselines=list(csv.DictReader(io.StringIO(files["FIXED_BASELINES.csv"].decode())))
            truth=lambda rs,k:sum(r[k]=="True" for r in rs)
            check={"scheduled":len(rows),"attempted":truth(rows,"attempted"),"verified":truth(rows,"verified"),
                   "successful":truth(rows,"supported_success"),"baselines_verified":truth(baselines,"verified"),
                   "baselines_successful":truth(baselines,"supported_success"),
                   "integrity_failures":sum(r["execution_status"]=="INTEGRITY_FAILURE" for r in rows+baselines)}
            if not all(v[key]==value for key,value in check.items()) or len({r["slot_id"] for r in rows})!=len(rows):
                raise ValueError("Verification totals disagree with archive rows")
        elif v["status"]!="BLOCKED" or v["scheduled"] is not None:
            raise ValueError("Unsupported partial archive")
        return v


def _manifest(files):
    return "".join(f"{digest(files[n])}  {n}\n" for n in sorted(files)).encode()


def collect(run_dir, kit_root=None, downloads=None, reveal=False):
    """Offline, non-overwriting snapshot. downloads may be a temporary directory during gate tests."""
    run = Path(run_dir).resolve(strict=True)
    if not run.is_dir():
        raise ValueError("Missing run directory")
    try:
        files = _privacy_check(_outputs(run))
    except (ValueError,TypeError,KeyError,OSError,IndexError,AssertionError) as err:
        print(f"Bounded verification failure ({type(err).__name__}). Details retained locally.",file=sys.stderr)
        files = _blocked(err)
    stamp=dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    dest=Path(downloads).expanduser().resolve() if downloads is not None else (Path.home()/"Downloads").resolve()
    dest.mkdir(parents=True,exist_ok=True)
    snaps=run/"snapshots"
    if snaps.is_symlink():
        raise ValueError("Unsafe snapshot location")
    snaps.mkdir(exist_ok=True,mode=0o700)
    folder=snaps/stamp
    folder.mkdir(mode=0o700)
    files["SHA256SUMS.txt"]=_manifest(files)
    name=f"ME295_Overnight_Return_{stamp}.zip"
    local=folder/name
    with zipfile.ZipFile(local,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for member,content in sorted(files.items()):
            z.writestr(member,content)
            with (folder/member).open("xb") as f:
                f.write(content)
    v=check_archive(local)
    out=dest/name
    try:
        with local.open("rb") as src, out.open("xb") as target:
            shutil.copyfileobj(src,target)
            target.flush()
            os.fsync(target.fileno())
    except OSError:
        print("Verified archive retained at",local)
        raise
    if digest(local.read_bytes()) != digest(out.read_bytes()):
        raise ValueError("Export copy hash mismatch")
    print(f"{v['mode']} {v['status']}. Scheduled {v['scheduled']}, attempted {v['attempted']}, "
          f"verified {v['verified']}, supported {v['successful']}.")
    print("Return ZIP:",out)
    print(f"{out.stat().st_size} bytes. SHA256 {digest(out.read_bytes())}")
    if reveal and sys.platform=="darwin":
        try:
            opened=subprocess.run(["open","-R",str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            if opened.returncode:
                print("Finder did not reveal the ZIP. Use the path printed above.")
        except (OSError,subprocess.TimeoutExpired):
            print("Finder did not reveal the ZIP. Use the path printed above.")
    return out

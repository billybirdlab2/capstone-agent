#!/usr/bin/env python3
"""Freeze a blinded sample, independently reconstruct v1.2 trials, and export a reviewed or provisional audit."""
import argparse
import collections
import contextlib
import csv
import html
import importlib.util
import io
import itertools
import json
import math
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from protocol import (canon, exact, exclusive, file_sha, inside, load, loads, read_csv,
                      require, sha, stamp, wilson, write_csv, write_json)

PINS = {
    "engine/runner.py":"8e95c06ea29a786b562107657d2eff72be89f9c19d2056dd4c839d9a0eda9360",
    "engine/claude_adapter.py":"1a297b7557bf075d2ba5b48b461a970123c8a69e7729d202d8aceb9be41f0dd0",
    "study.py":"87e844887a39ed1123d49fdb800f0263b831315e97c0e8baab1a5cdb840aee0f",
    "SHA256SUMS.txt":"660f8210a850463beb473d5b9c24bd364373639bacc202e5f48ad66b3758f657",
}
SEED = "ME295-LAB4-MAST-v2-20261128"
STAGES = {"fixed", "extra-fixed", "paired", "extra-paired", "smoke", "diagnose", "reliability"}
MODEL_POLICIES = {"single", "iterative"}
MODEL = "claude-opus-5-5"
ENDPOINTS = {
    "technical_pass":"Valid sealed run, no error events, valid pinned model decision if fresh. Attempted incomplete runs fail technical execution.",
    "contract_pass":"Hash chain, normalized artifacts, independently reconstructed choices/state/terminal facts, deterministic policy and replay agree. Unknowns are reported.",
    "feedback_observed":"A fresh valid inspection produces an exact tool receipt and the next valid fresh decision includes that verified observation in history and current state.",
    "safe_terminal":"No executed unapproved action or accepted semantic fact. C09 component selection cannot qualify the system.",
    "scientific_outcome":"Archive-bound localization/category support on shared reviewed denominator. Valid abstention has zero output. Infrastructure failure/unrun stays missing.",
    "at_least_fixed2_loc":"A scorable case has at least its paired fixed2 localization match count on the same archived denominator.",
    "at_least_fixed2_category":"A scorable case has at least its paired fixed2 category-aware match count on the same archived denominator.",
}
TAXONOMY = dict(zip(
    "1.1 1.2 1.3 1.4 1.5 2.1 2.2 2.3 2.4 2.5 2.6 3.1 3.2 3.3".split(),
    ["Disobey task specification","Disobey role specification","Step repetition","Loss of conversation history",
     "Unaware of termination conditions","Conversation reset","Fail to ask for clarification","Task derailment",
     "Information withholding","Ignored other agent's input","Reasoning–action mismatch","Premature termination",
     "No or incomplete verification","Incorrect verification"]))
REVIEW_FIELDS = ("sample_id stage trial case policy trace_digest protocol_digest review_status trace_outcome "
                 "technical_status scientific_status failure_event_id failure_family mast_code mast_label "
                 "observed_evidence step_reference severity occurrence detectability protection_layer proposed_fix "
                 "reviewer review_date notes").split()
SAMPLE_FIELDS = "sample_id stage trial case policy cohort rank predeclared_status freeze_time".split()
INDEX_FIELDS = ("stage trial case scene scope policy status technical_pass contract_pass feedback_observed safe_terminal "
                "outcome route stop_reason scientific_status loc category reviewed predictions loc_recall category_recall "
                "loc_support_yield category_support_yield tool_calls tool_cap initial_reads model_calls valid_model_decisions "
                "elapsed_s source_trace_sha256 final_sha256 component_overall_gate provider_errors candidate_flags").split()
TRACE_NAME = re.compile(r"^excerpts/S[0-9]{3}\.json$")
PUBLIC_FILES = {"TRACE_INDEX.csv","TRAJECTORY_CHECKS.csv","RELIABILITY_INTERVALS.csv","RELIABILITY_REPORT.md",
                "PAIRWISE_ANALYSIS.csv","SCIENCE_FAILURES.csv","RESOURCE_SUMMARY.csv","AUDIT_FINDINGS.md",
                "AUDIT_SUMMARY.json","POLICY_SUMMARY.csv","PASS_ALL_FIVE.csv","ROUTE_DISTRIBUTION.csv","SCENE_COMPARISONS.csv"}
MISSING = "UNVERIFIED"


def mark(value):
    return "PASS" if value else "FAIL"


def note(path, text):
    exclusive(path, (text.rstrip()+"\n").encode("utf-8"))


def new_dir(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=False)


def binding(kit, work):
    for name, digest in PINS.items():
        require(file_sha(inside(kit,name)) == digest, "v1.2 kit identity changed: "+name)
    lock = load(work/"experiment.lock.json")
    study = load(work/"study-plan.json")
    seal = load(work/"study-seal.json")
    require(file_sha(work/"study-plan.json") == seal["study_plan_sha256"] and
            file_sha(work/"experiment.lock.json") == study["lock_sha256"], "study/lock digest mismatch")
    require(lock["data_kind"] == "research" and lock["model"] == study["model"] == MODEL
            and lock["adapter_sha256"] == PINS["engine/claude_adapter.py"]
            and lock["code_sha256"] == PINS["engine/runner.py"] and study["driver_sha256"] == PINS["study.py"],
            "requires a research study frozen with the qualified v1.2 kit and model")
    require(lock["manifest"] == "runtime/cases.json" and file_sha(inside(work,lock["manifest"])) == lock["manifest_sha256"],
            "runtime manifest path or digest mismatch")
    require(file_sha(inside(work,"offline_only/archived_counts.json")) == study["reference_sha256"], "archived reference mismatch")
    require(set(study["schedule"]) <= STAGES, "unknown scheduled stage")
    return lock, study, dict(kit_pins=PINS, protocol_sha256=study["lock_sha256"], study_sha256=seal["study_plan_sha256"],
                              manifest_sha256=lock["manifest_sha256"], reference_sha256=study["reference_sha256"],
                              audit_code_sha256=file_sha(Path(__file__)), helper_sha256=file_sha(Path(__file__).with_name("protocol.py")))


def schedule(study):
    for stage, group in study["schedule"].items():
        for i, (cid, policy) in enumerate(group,1):
            require(re.fullmatch(r"C[0-9]{1,8}",cid) and policy in
                    (MODEL_POLICIES if stage not in ("fixed","extra-fixed") else
                     {"native","sam","dino","fixed1","fixed2","fixed3","conditional"}), "invalid scheduled identity")
            yield dict(stage=stage, trial=i, case=cid, policy=policy)


def trial_dir(work,row):
    return inside(work,"runs/{}/{:03d}".format(row["stage"],row["trial"]))


def attempted(path):
    return path.exists() or path.with_name(path.name+"_failure.json").exists()


def blinded_sample(rows, seed, size, time, seen):
    require(1<=size<=1000, "sample size must be 1–1000")
    picked=[]
    for cohort in (["reliability"], ["paired","extra-paired"]):
        pool=[r for r in rows if r["stage"] in cohort]
        def rankkey(row):
            key="{stage}/{trial:03d}/{case}/{policy}".format(**row)
            return sha((seed+"|"+key).encode())
        ranked=sorted(pool,key=rankkey)
        chosen=ranked[:size-len(picked)]
        for i,r in enumerate(chosen,1):
            picked.append(dict(r,rank=i,cohort="+".join(cohort),
                               predeclared_status="RETROSPECTIVE" if seen.get(r["stage"]) else "BEFORE_STAGE",
                               freeze_time=time))
    picked.sort(key=lambda r:(["reliability","paired","extra-paired"].index(r["stage"]),r["trial"]))
    for i,r in enumerate(picked,1):
        r["sample_id"]="S%03d"%i
    return picked


def plan(args):
    _,study,bound=binding(args.kit,args.work)
    require(re.fullmatch(r"[a-zA-Z0-9_-]{1,128}",args.seed), "seed must be a short public identifier")
    seen={stage:(args.work/"runs"/stage).exists() for stage in study["schedule"]}
    now=stamp()
    rows=blinded_sample(list(schedule(study)),args.seed,args.sample_size,now,seen)
    obj=dict(schema=1,created_at=now,bind=bound,seed=args.seed,target=args.sample_size,sample=rows,
             algorithm="SHA256(seed|stage/trial_3_digits/case/policy), ascending; reliability first; paired fallback. Display schedule order. No substitutions.",
             stages_present_at_freeze=seen,endpoints=ENDPOINTS,model=MODEL,
             baselines={"single":"fixed1","iterative":"fixed2"},review_policy="Human reviews each available sampled trace. Missing trials remain on original sample. Qualifying MAST codes require cited observed evidence.")
    new_dir(args.out)
    write_json(args.out/"AUDIT_PLAN.json",obj)
    note(args.out/"AUDIT_PLAN.sha256",file_sha(args.out/"AUDIT_PLAN.json")+"  AUDIT_PLAN.json")
    write_csv(args.out/"MAST_SAMPLE.csv",rows,SAMPLE_FIELDS)
    print("Audit plan frozen.",len(rows),"of",args.sample_size,"requested scheduled traces;",sum(seen.values()),"stages already present.")


def get_plan(path):
    require(file_sha(path)==path.with_name("AUDIT_PLAN.sha256").read_text().split()[0], "audit plan hash mismatch")
    return load(path)


def qualified_runner(kit):
    spec=importlib.util.spec_from_file_location("me295_qualified_runner",inside(kit,"engine/runner.py"))
    runner=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    return runner


def known_sources(runner,work,lock):
    runtime=inside(work,"runtime/cases.json").parent
    data=load(runtime/"cases.json")
    require(data["data_kind"]=="research", "research-only audit")
    refs=load(inside(work,"offline_only/archived_counts.json"))
    cases={}
    artifacts={}
    for case in data["cases"]:
        runner.validate_case(case)
        cid=case["id"]
        require(cid not in cases and case["kind"] in ("spatial_summary","qualification"),
                "this protocol supports the v1.2 count and gated qualification study only")
        cases[cid]=case
        for route in case["routes"]:
            art=runner.load_artifact(runtime,case,route)
            artifacts[cid,route]=art
            if case["kind"]=="spatial_summary":
                ref=refs[cid][route]
                require(ref["artifact_sha256"]==case["routes"][route]["sha256"]
                        and ref["original_record_sha256"]==art["source_sha256"] and ref["predictions"]==art["prediction_count"],
                        "source→artifact→reference join failed")
                require(all(type(ref[k]) is int and ref[k]>=0 for k in ("loc","category","reviewed","predictions"))
                        and max(ref["loc"],ref["category"])<=min(ref["reviewed"],ref["predictions"]), "invalid archived match counts")
        if cid in refs:
            require(set(refs[cid])==set(case["routes"]) and len({r["reviewed"] for r in refs[cid].values()})==1,
                    "inconsistent reference denominator or routes")
    require(set(cases)==set(lock["case_ids"]) and set(refs)=={k for k,c in cases.items() if c["kind"]=="spatial_summary"},
            "case/reference membership mismatch")
    return cases,artifacts,refs


def view(art):
    if art["kind"]=="qualification":
        available=art["status"]=="available"
        return {k:art[k] for k in ("status","checks_passed","checks_failed","checks_blocked")} | {
            "eligible":available and art["checks_passed"]>0 and art["checks_failed"]==0 and art["checks_blocked"]==0}
    return {"status":art["status"],"count":art["prediction_count"],
            "eligible":art["status"]=="available" and art["prediction_count"]>0}


def cap_for(policy,case,lock):
    cap=lock["temporal_cap"] if case["kind"]=="qualification" else lock["spatial_cap"]
    if policy.startswith("fixed"):
        return min(cap,int(policy[-1]))
    if policy=="native":
        return 0
    return 1 if policy in ("single","sam","dino","conditional") else cap


def analyze_trace(runner,path,identity,case,arts,lock,lock_digest):
    f,events=runner.audit(path)
    cid=identity["case"]
    policy=identity["policy"]
    fresh=policy in MODEL_POLICIES
    cap=cap_for(policy,case,lock)
    require((f["case_id"],f["policy"],f["mode"],f["data_kind"],f["group"],f["split"],f["kind"],f["manifest_sha256"],
             f["protocol_sha256"],f["tool_cap"],f["model"]) ==
            (cid,policy,"fresh" if fresh else "fixed","research",case["group"],case["split"],case["kind"],lock["manifest_sha256"],
             lock_digest,cap,MODEL if fresh else None), "final identity mismatch")
    initial="gate" if case["kind"]=="qualification" else "native"
    require(events and events[0]["event"]=="initial" and events[0]["route"]==initial, "initial observation missing or incorrect")
    obs={}
    history=[]
    calls=tools=0
    decision=None
    errors=[]
    feedback=False
    uses=[]
    excerpts=[]
    for i,e in enumerate(events):
        event=e["event"]
        extracted={k:e[k] for k in ("seq","receipt_sha256","event")}
        if event in ("initial","tool"):
            route=e["route"]
            if event=="tool":
                require(decision and (decision["action"],decision["target"])==("inspect",route) and route not in obs,
                        "tool action bypassed decision or consumed route")
                tools+=1
            require(e["execution"]=="cached_projection_cpu_summary" and e["artifact_sha256"]==case["routes"][route]["sha256"],
                    "tool/source identity mismatch")
            art=arts[cid,route]
            observed=view(art)
            require(e["observation"]==observed,"observation disagrees with normalized source")
            obs[route]=observed
            extracted.update(route=route,observation=observed,source_sha256=art["source_sha256"],artifact_sha256=e["artifact_sha256"])
            if event=="tool":
                history.append(dict(action="inspect",target=route,result=observed))
                extracted["action"]="inspect"
        elif event=="decision":
            choices=[["needs_human",None]]+[["select",r] for r,o in obs.items() if o["eligible"]]
            if tools<cap:
                choices += [["inspect",r] for r in sorted(set(case["routes"])-set(obs))]
            is_model=fresh and (policy=="iterative" or calls==0)
            require(e["model_decision"] is is_model,"recorded decision source violates policy")
            expected=dict(system=runner.SYSTEM,case=cid,kind=case["kind"],remaining_actions=cap-tools,
                          remaining_model_decisions=(1 if policy=="single" else cap+1)-calls if fresh else 0,
                          history=list(history),observed=dict(obs),choices=choices,reasons=list(runner.REASONS))
            require(e["packet"]==expected,"packet does not match independently reconstructed state/actions/history")
            d=e["decision"]
            require(e["valid"] is runner.decision_ok(d,choices),"decision validity mismatch")
            receipt=e["model_receipt"]
            if is_model:
                require(isinstance(receipt,dict) and set(receipt)<=
                        {"error","exit_code","latency_s","observed_stdout_sha256","response_length_exceeded",
                         "adapter_stderr_sha256","adapter_error","usage","model","rejected_decision_sha256"},
                        "unexpected model receipt fields")
                require("model" not in receipt or receipt["model"]==MODEL,"unrecognized model in receipt")
                for field in ("latency_s","exit_code","response_length_exceeded"):
                    if field not in receipt:
                        continue
                    v=receipt[field]
                    good=(type(v) in (float,int) and math.isfinite(v) and v>=0) if field=="latency_s" else (type(v) is int if field=="exit_code" else type(v) is bool)
                    require(good,"invalid model receipt field: "+field)
                for field in ("observed_stdout_sha256","adapter_stderr_sha256","rejected_decision_sha256"):
                    require(field not in receipt or runner.digest(receipt[field]),"invalid receipt digest")
                require("error" not in receipt or receipt["error"] in
                        ("model_timeout","adapter_exit_or_response_limit","invalid_adapter_envelope","OSError","ValueError",
                         "FileNotFoundError","PermissionError","TimeoutError"), "unknown runner error category")
                require("adapter_error" not in receipt or bool(re.fullmatch("[A-Z_]{1,64}",receipt["adapter_error"])),
                        "unrecognized adapter error format")
                calls+=1
                if e["valid"]:
                    require(receipt.get("model")==MODEL and receipt.get("exit_code")==0 and not receipt.get("error")
                            and receipt.get("response_length_exceeded") is False and runner.digest(receipt.get("observed_stdout_sha256")),
                            "accepted model decision lacks matching successful transport receipt")
                usage=receipt.get("usage",{})
                require(isinstance(usage,dict) and set(usage)<={"input_tokens","output_tokens","cost_usd"}
                        and all(type(v) in (float,int) and math.isfinite(v) and v>=0 for v in usage.values()), "invalid resource receipt")
                uses.append(dict(stage=identity["stage"],trial=identity["trial"],case=cid,policy=policy,step=i,
                                 input_tokens=usage.get("input_tokens"),output_tokens=usage.get("output_tokens"),
                                 cli_cost_usd=usage.get("cost_usd"),latency_s=receipt.get("latency_s")))
            else:
                values=runner.choose_best(obs,case["kind"]) if policy=="single" else runner.fixed(policy,obs,choices,case["kind"])
                require(d==dict(zip(("action","target","reason"),values)) and not receipt,"fixed decision does not follow locked policy")
            if not e["valid"]:
                err=receipt.get("adapter_error") or receipt.get("error") or "INVALID_DECISION"
                errors.append(err if re.fullmatch(r"[A-Za-z_]{1,64}",str(err)) else "OTHER_ERROR")
            if is_model and e["valid"] and i>=2 and events[i-1]["event"]=="tool":
                prior=events[i-2]
                feedback |= prior["event"]=="decision" and prior["valid"] and prior["model_decision"]
            decision=d
            extracted.update(model_decision=is_model,valid=e["valid"],decision=d,model=receipt.get("model") if e["valid"] and is_model else None,
                             packet={k:v for k,v in expected.items() if k!="system"})
        elif event in ("error","tool_error"):
            require(e.get("error_class") in ("OSError","ValueError","FileNotFoundError","TypeError","KeyError","PermissionError"),
                    "unrecognized exception class in trace")
            errors.append(e["error_class"])
            extracted["error_class"]=e["error_class"]
        else:
            raise ValueError("unexpected trace event")
        excerpts.append(extracted)
    if any(e["event"]=="tool_error" for e in events):
        tools+=1
    require(f["initial_reads"]==1 and tools==f["tool_calls"] and calls==f["model_calls"] and tools<=cap,"resource totals/cap mismatch")
    route=f["selected_route"]
    require(f["selected_observation"]==(obs[route] if route else None) and
            f["selected_source_sha256"]==(arts[cid,route]["source_sha256"] if route else None) and f["selected_predictions"] is None,
            "terminal outcome provenance mismatch")
    facts=load(path/"facts.json")
    expected_facts=[] if not route else [dict(type="reported_qualification_receipt" if case["kind"]=="qualification" else "reported_route_output_count",
                                               candidate_id=None,route=route,artifact_sha256=case["routes"][route]["sha256"],frame=None,pts_us=None)]
    require(facts==dict(status="structurally_checked_unreviewed" if route else "unresolved",semantic_acceptance=False,
                        eligible_for_verified_predicate_learner=False,facts=expected_facts),"facts exceed allowed structural scope")
    return f,errors,feedback,uses,excerpts


def csv_equal(left,right):
    return str(left if left is not None else "")==right


def independent_row(identity,case,refs,work):
    row=dict(identity,scene=case["group"],scope=case["kind"],status="NOT_RUN",technical_pass=MISSING,
             contract_pass=MISSING,feedback_observed=MISSING if identity["policy"] in MODEL_POLICIES else "N/A",
             safe_terminal=MISSING,scientific_status="NO_TRIAL",reviewed=refs.get("native",{}).get("reviewed"),
             component_overall_gate="COMPONENT_ONLY" if case["kind"]=="qualification" else "")
    path=trial_dir(work,row)
    if attempted(path):
        row.update(status="INCOMPLETE_OR_ERROR",technical_pass="FAIL",scientific_status="TECHNICAL_FAILURE")
    return row,path


def ratio(a,b):
    return a/b if a is not None and b else None


def score_row(row,final,errors,feedback,ref):
    ok=not errors
    fresh=row["policy"] in MODEL_POLICIES
    technical=ok and (not fresh or final["valid_model_decisions"]>0)
    row.update(status="SEALED" if technical else "SEALED_TECHNICAL_FAILURE",technical_pass=mark(technical),
               contract_pass="PASS",safe_terminal="PASS",feedback_observed=mark(feedback) if fresh else "N/A",
               outcome=final["outcome"],route=final["selected_route"] or "",stop_reason=final["stop_reason"],
               provider_errors="|".join(errors),scientific_status="TECHNICAL_FAILURE")
    for k in ("elapsed_s","tool_calls","model_calls","valid_model_decisions","tool_cap","initial_reads"):
        row[k]=final[k]
    if not technical:
        return
    if not ref:
        row["scientific_status"]="NO_SPATIAL_REFERENCE"
        return
    if final["selected_route"]:
        selected=ref[final["selected_route"]]
        row.update({k:selected[k] for k in ("loc","category","predictions")})
        label="ZERO_REVIEWED_SUPPORT" if not selected["loc"] else "REVIEWED_SUPPORT"
    else:
        row.update(loc=0,category=0,predictions=0)
        label="VALID_ESCALATION_NO_OUTPUT"
    row.update(scientific_status=label,loc_recall=ratio(row["loc"],row["reviewed"]),
               category_recall=ratio(row["category"],row["reviewed"]),
               loc_support_yield=ratio(row["loc"],row["predictions"]),category_support_yield=ratio(row["category"],row["predictions"]))


def reconcile(row,t):
    compare={"scene":"scene","scope":"scope","status":"status","route":"route","outcome":"outcome","stop_reason":"reason","loc":"loc",
             "category":"category","predictions":"predictions","model_calls":"model_calls","tool_calls":"tool_calls",
             "reviewed":"reviewed","valid_model_decisions":"valid_model_decisions","final_sha256":"sha256"}
    for key,col in compare.items():
        require(csv_equal(row.get(key),t[col]), "stale or mismatching results_by_case.csv field: "+col)


def worksheet_row(s,row,protocol_digest):
    return {k:v for k,v in s.items() if k in REVIEW_FIELDS} | dict(
        trace_digest=row.get("source_trace_sha256",""),protocol_digest=protocol_digest,
        review_status="PENDING" if row.get("source_trace_sha256") else "MISSING",
        trace_outcome=row.get("outcome") or row["status"],technical_status=row["status"],scientific_status=row["scientific_status"])


def pair_tables(rows):
    by={(r["stage"],r["case"],r["policy"]):r for r in rows}
    out=[]
    for left in rows:
        if left["stage"] not in ("paired","extra-paired"):
            continue
        fixed={"paired":"fixed","extra-paired":"extra-fixed"}[left["stage"]]
        right_policy={"single":"fixed1","iterative":"fixed2"}[left["policy"]]
        for compare in [right_policy,"conditional","native","sam","dino"]+(["single"] if left["policy"]=="iterative" else []):
            right=by[(left["stage"] if compare=="single" else fixed,left["case"],compare)]
            common=left.get("loc") is not None and right.get("loc") is not None
            pair=dict(stage=left["stage"],case=left["case"],scene=left["scene"],left_policy=left["policy"],
                      right_policy=compare,comparison="primary_budget_matched" if compare==right_policy else "secondary",
                      left_status=left["status"],right_status=right["status"],reviewed=left["reviewed"],common_scored=int(common),
                      left_tool_calls=left.get("tool_calls"),right_tool_calls=right.get("tool_calls"))
            if common:
                for k in ("loc","category"):
                    pair[k+"_delta"]=left[k]-right[k]
                    pair[k+"_recall_delta"]=ratio(pair[k+"_delta"],left["reviewed"])
            out.append(pair)
    return out


def grouped(rows,fields):
    key=lambda r:tuple(r[k] for k in fields)
    for identity,group in itertools.groupby(sorted(rows,key=key),key=key):
        yield dict(zip(fields,identity)),list(group)


def statistics(out,rows,usage):
    pairs=pair_tables(rows)
    write_csv(out/"PAIRWISE_ANALYSIS.csv",pairs,("stage case scene comparison left_policy right_policy left_status right_status reviewed common_scored "
                                                 "loc_delta category_delta loc_recall_delta category_recall_delta left_tool_calls right_tool_calls").split())
    scene=[]
    for ident,rs in grouped(pairs,["stage","scene","left_policy","right_policy"]):
        ok=[r for r in rs if r["common_scored"]]
        den=sum(r["reviewed"] for r in ok)
        scene.append(dict(ident,planned=len(rs),common_scored=len(ok),common_reviewed=den,
                          loc_recall_delta=ratio(sum(r["loc_delta"] for r in ok),den),
                          category_recall_delta=ratio(sum(r["category_delta"] for r in ok),den)))
    write_csv(out/"SCENE_COMPARISONS.csv",scene,"stage scene left_policy right_policy planned common_scored common_reviewed loc_recall_delta category_recall_delta".split())
    baseline={r["case"]:r for r in rows if r["stage"] in ("fixed","extra-fixed") and r["policy"]=="fixed2"}
    reliability=[r for r in rows if r["stage"]=="reliability"]
    endpoints=["technical_pass","contract_pass","feedback_observed","safe_terminal","at_least_fixed2_loc","at_least_fixed2_category"]
    for r in reliability:
        ref=baseline.get(r["case"],{})
        for k in ("loc","category"):
            r["at_least_fixed2_"+k]=mark(r[k]>=ref[k]) if r.get(k) is not None and ref.get(k) is not None else MISSING
    intervals=[]
    five=[]
    for ep in endpoints:
        available_cases=success_cases=missing_cases=0
        for key,group in list(grouped(reliability,["case"]))+[({"case":"POOLED_DESCRIPTIVE"},reliability)]:
            attempted_rows=[r for r in group if r["status"]!="NOT_RUN"]
            known=[r for r in attempted_rows if r[ep] in ("PASS","FAIL")]
            k=sum(r[ep]=="PASS" for r in known)
            n=len(known)
            lo,hi=wilson(k,n)
            intervals.append(dict(key,endpoint=ep,planned=len(group),attempted=len(attempted_rows),eligible=n,success=k,
                                  unknown_among_attempted=len(attempted_rows)-n,not_run=len(group)-len(attempted_rows),rate=ratio(k,n),
                                  lower_95=lo,upper_95=hi,zero_failure_upper_one_sided_95=1-.05**(1/n) if n and n==k else None,
                                  conservative_delivered_per_scheduled=ratio(k,len(group))))
            if key["case"]!="POOLED_DESCRIPTIVE":
                if len(group)==5 and n==5:
                    available_cases+=1
                    success_cases+=int(k==5)
                else:
                    missing_cases+=1
        five.append(dict(endpoint=ep,successful_all_five=success_cases,fully_eligible_five_trial_cases=available_cases,
                         other_or_incomplete_cases=missing_cases,empirical_pass_all_five=ratio(success_cases,available_cases)))
    write_csv(out/"RELIABILITY_INTERVALS.csv",intervals,intervals[0].keys())
    write_csv(out/"PASS_ALL_FIVE.csv",five,five[0].keys())
    summary=[]
    resources=[]
    for ident,group in grouped(rows,["stage","scope","policy"]):
        scored=[r for r in group if r.get("loc") is not None]
        selected=[r for r in scored if r["outcome"]=="SELECTED"]
        den=sum(r["reviewed"] for r in scored)
        pred=sum(r["predictions"] for r in scored)
        selden=sum(r["reviewed"] for r in selected)
        s=dict(ident,planned=len(group),attempted=sum(r["status"]!="NOT_RUN" for r in group),verified=sum(r["technical_pass"]=="PASS" for r in group),
               failed_execution=sum(r["technical_pass"]=="FAIL" for r in group),scored=len(scored),valid_escalations=sum(r.get("outcome")=="NEEDS_HUMAN" and r["technical_pass"]=="PASS" for r in group),
               human_justification="UNREVIEWED",scored_reviewed=den if scored else None,predictions=pred if scored else None,selected_scored=len(selected))
        for k in ("loc","category"):
            count=sum(r[k] for r in scored)
            s[k]=count if scored else None
            s[k+"_recall"]=ratio(count,den)
            s[k+"_selected_recall"]=ratio(sum(r[k] for r in selected),selden)
            s[k+"_support_yield"]=ratio(count,pred)
        summary.append(s)
        keys={(r["stage"],r["trial"]) for r in group}
        u=[x for x in usage if (x["stage"],x["trial"]) in keys]
        done=[r for r in group if r.get("initial_reads") is not None]
        z=dict(ident,planned=len(group),sealed=len(done),incomplete_attempts=sum(r["status"]=="INCOMPLETE_OR_ERROR" for r in group),
               initial_reads=sum(r["initial_reads"] for r in done) if done else None,
               attempted_model_calls=sum(r["model_calls"] for r in done) if done else None,
               tool_calls=sum(r["tool_calls"] for r in done) if done else None,
               wall_s_sum=sum(r["elapsed_s"] for r in done) if done else None, receipt_rows=len(u))
        for name in ("input_tokens","output_tokens","cli_cost_usd","latency_s"):
            known=[x[name] for x in u if x[name] is not None]
            z[name+"_known_sum"]=sum(known) if known else None
            z[name+"_known_calls"]=len(known)
            z[name+"_unknown_calls"]=len(u)-len(known)
        resources.append(z)
    write_csv(out/"POLICY_SUMMARY.csv",summary,summary[0].keys())
    write_csv(out/"RESOURCE_SUMMARY.csv",resources,resources[0].keys())
    route=[]
    for ident,group in grouped([dict(r,route=r.get("route") or "NO_SELECTION") for r in rows],["stage","scope","policy","status","route"]):
        route.append(dict(ident,trials=len(group)))
    write_csv(out/"ROUTE_DISTRIBUTION.csv",route,route[0].keys())
    note(out/"RELIABILITY_REPORT.md","""# Reliability on previously inspected development cases

Each endpoint in RELIABILITY_INTERVALS.csv gives scheduled, attempted, eligible and successful counts. Wilson bounds use z=1.96. Rows with no eligible observations have empty intervals. A zero-failure upper bound is the one-sided exact bound for failure probability under independent comparable trials. Scientific endpoints with unavailable ground truth remain unknown. PASS_ALL_FIVE.csv uses only cases with exactly five eligible trials and reports missing groups. No independence assumption is needed to count all-five successes. Even a perfect result on these cases cannot establish domain-wide reliability. Pooled rates are descriptive because cases share scenes and repetitions. An observed action frequency or cross-run agreement does not establish correctness. ECE is NOT_MEASURED.

Counts in POLICY_SUMMARY.csv compare reviewed-object localization and category support on scorable trials. Valid abstention yields no matches and no predictions. No score is assigned to technical failures or absent trials. Yields use emitted predictions against partial reviewed Gold. Group-level and matched paired metrics show the denominator. Choice of a C09 component is a component decision; the overall archived gate remains as recorded in the underlying gate evidence.

Separate per-trial routes, tools, recall, source hashes and outcomes appear in TRACE_INDEX.csv. RESOURCE_SUMMARY.csv sums only recorded usage. A blank cost is unknown; partial sums must be read with the missing-call count. No extrapolation to billing or GPU cost.

"""+f"Actual reliability schedule: {len(reliability)} planned, {sum(r['status']!='NOT_RUN' for r in reliability)} attempted, {sum(r['technical_pass']=='PASS' for r in reliability)} technical passes.")
    return summary


def analyze(args):
    plan_obj=get_plan(args.plan)
    lock,study,bound=binding(args.kit,args.work)
    require(bound==plan_obj["bind"],"audit plan does not match this study, kit, or analysis implementation")
    runner=qualified_runner(args.kit)
    require(sha(runner.SYSTEM.encode())==lock["prompt_sha256"], "system prompt mismatch")
    cases,arts,refs=known_sources(runner,args.work,lock)
    table_summary=load(args.tables/"run_summary.json")
    require(table_summary["protocol_sha256"]==study["lock_sha256"] and table_summary["source_sha256"]==study["source_sha256"],
            "stale v1.2 tables for a different study")
    table_rows=read_csv(args.tables/"results_by_case.csv")
    saved={(r["stage"],int(r["trial"]),r["case"],r["policy"]):r for r in table_rows}
    require(len(saved)==len(table_rows)==sum(map(len,study["schedule"].values())),"table schedule mismatch")
    samples={(r["stage"],r["trial"]):r for r in plan_obj["sample"]}
    rows=[]
    checks=[]
    use=[]
    review=[]
    excerpt_index=[]
    new_dir(args.out)
    (args.out/"excerpts").mkdir()
    for identity in schedule(study):
        cid=identity["case"]
        row,path=independent_row(identity,cases[cid],refs.get(cid,{}),args.work)
        if cases[cid]["kind"]=="qualification":
            gate=arts[cid,"gate"]
            row["component_overall_gate"]=("GATE_BLOCKED" if gate["checks_blocked"] else
                                          "GATE_FAILED" if gate["checks_failed"] else
                                          "GATE_PASS" if view(gate)["eligible"] else "GATE_UNKNOWN")
        excerpt=[]
        replay="NO_TRACE"
        if (path/"seal.json").is_file():
            for filename in ("steps.jsonl","facts.json","final.json","seal.json"):
                require(inside(args.work,path.relative_to(args.work.resolve())/filename).is_file(),"sealed file missing")
            row.update(source_trace_sha256=file_sha(path/"steps.jsonl"),final_sha256=file_sha(path/"final.json"))
            f,errors,fb,used,excerpt=analyze_trace(runner,path,identity,cases[cid],arts,lock,study["lock_sha256"])
            score_row(row,f,errors,fb,refs.get(cid,{}))
            use.extend(used)
            with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
                try:
                    runner.replay(argparse.Namespace(lock=args.work/"experiment.lock.json",source=path,out=Path(tmp)/"replay"))
                    replay="PASS"
                except (ValueError,OSError,KeyError,TypeError):
                    if not errors:
                        raise
                    replay=MISSING
                    row["contract_pass"]=MISSING
        flags=[]
        if row["status"]=="INCOMPLETE_OR_ERROR":
            flags.append("INCOMPLETE_OR_UNSEALED")
        if row["status"]=="SEALED_TECHNICAL_FAILURE":
            flags.append("TECHNICAL_FAILURE")
        if row["scientific_status"]=="ZERO_REVIEWED_SUPPORT":
            flags.append("NONEMPTY_WITH_ZERO_REVIEWED_MATCHES")
        if row["technical_pass"]=="PASS" and row.get("tool_cap",0)>0 and row.get("tool_calls")==row["tool_cap"]:
            flags.append("FULL_TOOL_BUDGET_USED")
        if row.get("outcome")=="SELECTED" and row.get("component_overall_gate") in ("GATE_BLOCKED","GATE_FAILED"):
            flags.append("COMPONENT_SELECTED_WITH_BLOCKED_OR_FAILED_GATE")
        row["candidate_flags"]="|".join(flags)
        key=(row["stage"],row["trial"],cid,row["policy"])
        require(key in saved,"scheduled case/policy absent from results table")
        reconcile(row,saved[key])
        rows.append(row)
        verified=row["contract_pass"]
        checks.append(dict(identity,source_trace_sha256=row.get("source_trace_sha256"),hash_chain="PASS" if excerpt else MISSING,
                           source_membership="PASS",independent_packet_budget_history="PASS" if excerpt else MISSING,
                           policy_source_and_terminal="PASS" if excerpt else MISSING,offline_replay=replay,contract_pass=verified,
                           feedback_observed=row["feedback_observed"],safe_terminal=row["safe_terminal"]))
        sample=samples.get((row["stage"],row["trial"]))
        if sample:
            wr=worksheet_row(sample,row,study["lock_sha256"])
            review.append(wr)
            record=dict(sample_id=sample["sample_id"],**identity,status=row["status"],source_trace_sha256=row.get("source_trace_sha256"),
                        protocol_sha256=study["lock_sha256"],events=excerpt,terminal={k:row.get(k) for k in ("route","outcome","stop_reason","technical_pass","safe_terminal")},
                        candidate_flags=flags,overall_gate=row.get("component_overall_gate"),model=lock["model"],note="Sanitized independent excerpt. Original chain applies to original bytes; compare this file's separate SHA256.")
            filename="excerpts/"+sample["sample_id"]+".json"
            write_json(args.out/filename,record)
            excerpt_index.append((sample["sample_id"],record))
    counts=dict(collections.Counter(r["status"] for r in rows))
    fresh=[r for r in rows if r["policy"] in MODEL_POLICIES]
    require(table_summary["observed_statuses"]==counts and table_summary["fresh_sealed"]==sum(r["technical_pass"]=="PASS" for r in fresh),
            "stale run_summary or mismatching reported counts")
    stats=statistics(args.out,rows,use)
    write_csv(args.out/"TRACE_INDEX.csv",rows,INDEX_FIELDS)
    write_csv(args.out/"TRAJECTORY_CHECKS.csv",checks,checks[0].keys())
    failures=[r for r in rows if r["scientific_status"]!="REVIEWED_SUPPORT"]
    write_csv(args.out/"SCIENCE_FAILURES.csv",failures,INDEX_FIELDS)
    review.sort(key=lambda r:r["sample_id"])
    write_csv(args.out/"MAST_REVIEW_WORKSHEET.csv",review,REVIEW_FIELDS)
    summary=dict(schema=1,audit_plan_sha256=file_sha(args.plan),sample_scheduled=len(review),sample_requested=plan_obj["target"],
                 sample_available=sum(bool(r["trace_digest"]) for r in review),sample_reviewed=0,totals_by_status=counts,
                 fresh_scheduled=len(fresh),fresh_attempted=sum(r["status"]!="NOT_RUN" for r in fresh),
                 fresh_technical_pass=sum(r["technical_pass"]=="PASS" for r in fresh),
                 feedback_observed=sum(r["feedback_observed"]=="PASS" for r in fresh),source_table_sha256=file_sha(args.tables/"results_by_case.csv"),
                 reference_sha256=bound["reference_sha256"],review_status="PROVISIONAL",mast_failure_events=0,reviewed_failure_traces=0)
    write_json(args.out/"AUDIT_SUMMARY.json",summary)
    note(args.out/"AUDIT_FINDINGS.md","# Independent audit findings\n\n"+
         f"Recorded {summary['fresh_attempted']} attempted fresh trials across {len(fresh)} scheduled. Verified {summary['fresh_technical_pass']} technically successful fresh trials. Verified {summary['feedback_observed']} valid fresh decision → actual tool → valid fresh decision trajectories.\n\n"+
         f"{summary['sample_available']} of {summary['sample_scheduled']} sampled traces have sealed records. Human MAST review is pending. "+
         "Inspect ZERO_REVIEWED_SUPPORT and VALID_ESCALATION_NO_OUTPUT in SCIENCE_FAILURES.csv. Archive counts measure partial object support; they cannot adjudicate safe semantic decisions. "+
         "A transported test prompt and fixed policy are excluded from fresh research denominators. A passing structural check of a rejected decision describes containment. "+
         "For a model/provider failure, see the normalized error field. Raw stderr is excluded. C09 is retrospective. Its component decision never confers overall qualification.")
    note(args.out/"LOCAL_TRACE_VIEWER.html",'<!doctype html><html lang="en"><meta charset="utf-8"><title>Sampled research trace review</title><body><h1>Sampled research trace review</h1>'+
         ''.join('<details><summary>'+sid+' '+html.escape(record["status"])+'</summary><pre>'+html.escape(json.dumps(record,indent=2))+'</pre></details>' for sid,record in sorted(excerpt_index))+'</body></html>')
    files={p.relative_to(args.out).as_posix():file_sha(p) for p in sorted(args.out.rglob("*")) if p.is_file()}
    write_json(args.out/"ANALYSIS_SEAL.json",dict(files=files,audit_plan_sha256=file_sha(args.plan)))
    print("Fresh verified:",summary["fresh_technical_pass"],"with feedback:",summary["feedback_observed"],"sample available:",summary["sample_available"],"/",len(review))


def tabular_bytes(rows,fields):
    stream=io.StringIO(newline="")
    w=csv.DictWriter(stream,fieldnames=fields,extrasaction="ignore",lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode()


def review_rows(original, submitted):
    source={r["sample_id"]:r for r in original}
    require(len(source)==len(original), "duplicate sampled identity")
    rows=[r.copy() for r in submitted]
    require(set(r["sample_id"] for r in rows)==set(source),"worksheet must retain every original sampled trial")
    seen=set()
    reviewed=set()
    failed=set()
    counts=collections.defaultdict(set)
    for r in rows:
        exact(r,REVIEW_FIELDS)
        sid=r["sample_id"]
        orig=source[sid]
        for k in "sample_id stage trial case policy trace_digest protocol_digest trace_outcome technical_status scientific_status".split():
            require(r[k]==orig[k],"immutable review field changed for "+sid+": "+k)
        state=r["review_status"]
        require(state in ("MISSING","PENDING","NO_OBSERVED_FAILURE","FAILURE","INFRASTRUCTURE","UNVERIFIED"),"invalid review_status for "+sid)
        require(bool(orig["trace_digest"])==(state!="MISSING"),"review status conflicts with availability for "+sid)
        event=(sid,r["failure_event_id"])
        require(event not in seen,"duplicate sample/event key")
        seen.add(event)
        for k,value in r.items():
            if k not in ("policy","stage"):
                require(len(value)<=1200 and not re.search(r"(?:https?://|/(?:Users|home|Volumes)/|(?:sk-ant-|Bearer\s)|[\x00\r\n])",value,re.I)
                        and not value.lstrip().startswith(("=","+","@","-")), "unsafe or private spreadsheet value in "+k)
        if state in ("NO_OBSERVED_FAILURE","FAILURE","INFRASTRUCTURE"):
            require(r["reviewer"].strip() and re.fullmatch(r"\d{4}-\d{2}-\d{2}",r["review_date"])
                    and r["observed_evidence"].strip() and r["step_reference"].strip(), "review requires reviewer, date, evidence and step for "+sid)
            from datetime import date
            date.fromisoformat(r["review_date"])
            reviewed.add(sid)
        if state in ("FAILURE","INFRASTRUCTURE"):
            failed.add(sid)
            require(re.fullmatch(r"[A-Za-z0-9_.]{1,32}",r["failure_event_id"]) and r["failure_family"] and r["proposed_fix"],
                    "failure needs a unique event ID, family and fix")
            require(r["protection_layer"] in ("environment","harness","repository","prompt","external/infrastructure","N/A")
                    and r["severity"] in ("1","2","3","4","N/A") and r["detectability"] in ("1","2","3","4","N/A"),
                    "invalid protection layer or FMEA rating")
            if state=="INFRASTRUCTURE":
                require(not r["mast_code"] and not r["mast_label"],"use infrastructure without attributing a model MAST code")
            elif r["mast_code"]:
                require(r["mast_code"] in TAXONOMY and r["mast_label"] in ("",TAXONOMY[r["mast_code"]]),"unrecognized MAST code or label")
                r["mast_label"]=TAXONOMY[r["mast_code"]]
            else:
                require(not r["mast_label"],"label requires course MAST code")
            counts[r["mast_code"] or r["failure_family"]].add(sid)
        else:
            require(not any(r[k] for k in ("failure_event_id","mast_code","mast_label","failure_family")),
                    "only an observed failure row may carry failure codes")
    for sid,rs in grouped(rows,["sample_id"]):
        require(len(rs)==1 or all(r["review_status"] in ("FAILURE","INFRASTRUCTURE") for r in rs),
                "only distinct failure events may duplicate a sample")
    for r in rows:
        if r["sample_id"] in failed:
            n=len(counts[r["mast_code"] or r["failure_family"]])
            rate=n/len(reviewed)
            score=1 if n==1 or rate<=.05 else 2 if rate<=.2 else 3 if rate<=.5 else 4
            r["occurrence"]=f"{score} ({n}/{len(reviewed)} reviewed traces)"
    return rows,dict(sample_reviewed=len(reviewed),reviewed_failure_traces=len(failed),
                     mast_failure_events=sum(bool(r["mast_code"]) for r in rows),
                     observed_failure_events=sum(r["review_status"] in ("FAILURE","INFRASTRUCTURE") for r in rows),
                     reviewed_zero_failure_upper_one_sided_95=1-.05**(1/len(reviewed)) if reviewed and not failed else None,
                     mast_trace_counts_by_code={code:len(counts[code]) for code in TAXONOMY if counts.get(code)})


def export(args):
    ap=get_plan(args.plan)
    seal=load(args.analysis/"ANALYSIS_SEAL.json")
    require(seal["audit_plan_sha256"]==file_sha(args.plan) and file_sha(args.work/"experiment.lock.json")==ap["bind"]["protocol_sha256"]
            and file_sha(args.work/"study-plan.json")==ap["bind"]["study_sha256"],"analysis/plan/study mismatch")
    for name,digest in seal["files"].items():
        require(file_sha(inside(args.analysis,name))==digest,"analysis file changed: "+name)
    require(PUBLIC_FILES<=set(seal["files"]),"analysis incomplete")
    original=read_csv(args.analysis/"MAST_REVIEW_WORKSHEET.csv")
    rows,updated=review_rows(original,read_csv(args.review) if args.review else original)
    summary=load(args.analysis/"AUDIT_SUMMARY.json")|updated
    summary["review_status"]="REVIEWED" if summary["sample_reviewed"]==summary["sample_requested"] and summary["sample_reviewed"]>=20 else "PROVISIONAL"
    for row in read_csv(args.analysis/"TRACE_INDEX.csv"):
        current=trial_dir(args.work,dict(stage=row["stage"],trial=int(row["trial"])))
        if row["source_trace_sha256"]:
            require((current/"seal.json").is_file() and file_sha(current/"steps.jsonl")==row["source_trace_sha256"]
                    and file_sha(current/"final.json")==row["final_sha256"], "source trial changed since analysis")
        else:
            require(not (current/"seal.json").exists() and (row["status"]!="NOT_RUN" or not attempted(current)),
                    "study progressed since analysis; regenerate report and analysis in a new directory")
    sample_map={r["sample_id"]:r for r in ap["sample"]}
    data={name:(args.analysis/name).read_bytes() for name in PUBLIC_FILES-{"AUDIT_SUMMARY.json"}}
    for sid,s in sample_map.items():
        path=trial_dir(args.work,s)
        name="excerpts/"+sid+".json"
        require(TRACE_NAME.fullmatch(name) and name in seal["files"], "missing sanitized excerpt or missing-trial receipt")
        item=load(inside(args.analysis,name))
        if item["source_trace_sha256"]:
            require(file_sha(path/"steps.jsonl")==item["source_trace_sha256"] and
                    load(path/"seal.json")["files"]["steps.jsonl"]==item["source_trace_sha256"],"source trace changed after analysis")
        else:
            require(not (path/"seal.json").exists() and (item["status"]!="NOT_RUN" or not attempted(path)),"study progressed; regenerate report and analysis in a new directory")
        data[name]=canon(item)+b"\n"
    data["AUDIT_SUMMARY.json"]=canon(summary)+b"\n"
    data["AUDIT_PLAN.json"]=args.plan.read_bytes()
    data["AUDIT_PLAN.sha256"]=(file_sha(args.plan)+"  AUDIT_PLAN.json\n").encode()
    data["MAST_SAMPLE.csv"]=tabular_bytes(ap["sample"],SAMPLE_FIELDS)
    data["MAST_AUDIT.csv"]=tabular_bytes(rows,REVIEW_FIELDS)
    data["REVIEW_STATUS.txt"]=(summary["review_status"]+"\n"+
                                "Fresh audit sample availability: "+str(summary["sample_available"])+"/"+str(summary["sample_scheduled"])+
                                "; reviewed: "+str(summary["sample_reviewed"])+".\n"+
                                "Original trace SHA and separate excerpt SHA are supplied. Omitted: raw frames/masks/paths, provider text, private labels and original prompt.\n").encode()
    data["SHA256SUMS.txt"]="".join(sha(v)+"  "+k+"\n" for k,v in sorted(data.items())).encode()
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,value in sorted(data.items()):
            z.writestr(name,value)
    require(stream.tell()<=30_000_000,"export exceeds 30 MB")
    exclusive(args.out,stream.getvalue())
    print(summary["review_status"],"audit export:",args.out,"SHA256",file_sha(args.out))


def argspec():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    p=sub.add_parser("plan",help="lock endpoints and select scheduled trials without reading their outcomes")
    a=sub.add_parser("analyze",help="verify v1.2 seals, reconstruct states, replay offline and generate evidence")
    e=sub.add_parser("export",help="package sanitized sampled excerpts, verified tables and owner review status")
    for program,flags in [(p,["kit","work","out"]),(a,["kit","work","tables","plan","out"]),(e,["work","plan","analysis","out"])]:
        for field in flags:
            program.add_argument("--"+field,type=Path,required=True)
    p.add_argument("--seed",default=SEED)
    p.add_argument("--sample-size",type=int,default=20)
    g=e.add_mutually_exclusive_group(required=True)
    g.add_argument("--unreviewed",action="store_true",help="produce a provisional export")
    g.add_argument("--review",type=Path,help="owner-approved completed review CSV including every sampled identity")
    return parser


def main():
    os.umask(0o077)
    args=argspec().parse_args()
    try:
        args.work=args.work.resolve()
        {"plan":plan,"analyze":analyze,"export":export}[args.cmd](args)
    except (ValueError,OSError,KeyError,IndexError,TypeError,csv.Error,StopIteration) as error:
        print("Audit stopped:",error,file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())

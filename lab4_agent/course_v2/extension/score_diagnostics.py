#!/usr/bin/env python3
"""Recompute sealed diagnostic trajectories, then compare to separately frozen human judgments."""
import argparse
import sys
from itertools import combinations
from pathlib import Path
from rich_common import (POLICIES, canon, csvout, exclusive, fresh_dir, hfile, read_case_data, readj,
                         require, sha, writej)
from diagnostic_runner import inputs, stage_rows

def mechanical(data,answer):
    """Independent arithmetic for factual support; comparison says nothing about physical mask identity."""
    if answer in (None,"needs_human"):
        return None
    if data["kind"]=="qualification":
        broken={p["mode"] for p in data["probes"] if p["status"] in ("FAIL","BLOCKED")}
        allowed=set()
        if "restart" in broken and data["restart_reason"] == "boundary_reproduction":
            allowed.add("restart_boundary")
        if "restart" in broken and data["restart_reason"] == "other":
            allowed.add("other_restart_failure")
        if "remove" in broken:
            allowed.add("removal_failure")
        return answer in allowed
    available={lane: [r["visible"] for r in rows if r["saved"] and not r["refresh"]]
               for lane,rows in data["lanes"].items()}
    if any(not v for v in available.values()):
        return None
    if data["kind"]=="technical_window":
        states=[]
        for lane,rows in data["lanes"].items():
            lane_off=[r for r in rows if r["saved"] and not r["refresh"]]
            registered=any(r["active"] for r in lane_off)
            visible=any(r["visible"] for r in lane_off)
            states.append("registration_and_visibility" if registered and visible else "registration_only"
                          if registered else "visibility_only" if visible else "neither_property")
        return answer==(states[0] if len(set(states))==1 else "mixed_routes")
    positive=tuple(k for k in ("A","B") if max(available[k])>0)
    return answer=={("A","B"):"both_routes",("A",):"route_A_only",("B",):"route_B_only",():"neither_route"}[positive]

def multistep(events):
    valid = [e["seq"] for e in events if e["event"]=="decision" and e["authority"]=="model" and e["valid"]]
    return any(any(d < e["seq"] for d in valid) and any(d > e["seq"] for d in valid) for e in events
               if e["event"]=="feedback" and e["observation"]["status"]=="available")

def analyze(a):
    work=a.work.resolve()
    lock,cases=inputs(work)
    require(hfile(a.reference)==lock["reference_sha256"],"Private reference differs from frozen digest")
    refs=readj(a.reference)
    require(refs["manifest_sha256"]==lock["manifest_sha256"],"Reference/run protocol mismatch")
    byref={r["case_id"]:r for r in refs["cases"]}
    rows=[]; excerpts={}
    for policy in POLICIES:
        for c,state,f,events in stage_rows(work,lock,cases,policy):
            data=read_case_data(work,c); r=byref[c["id"]]
            reviewed=r["reference_status"]=="REVIEWED"
            require(r["artifact_sha256"]==c["artifact_sha256"],"Private reference/case binding differs")
            calls=sum(e["event"]=="model_request" for e in events)
            # A retained unsealed prefix reports reserved requests only. Scientific decisions,
            # feedback, token totals and dollar amounts require a sealed, independently replayed trial.
            scored_events=events if f else []
            received=[e for e in scored_events if e["event"]=="decision" and e["authority"]=="model"]
            usage=[e.get("receipt",{}).get("usage",{}) for e in received]
            reported=sum("cost_usd" in u for u in usage)
            valid=sum(e["valid"] for e in received)
            inspected={e["tool"] for e in scored_events if e["event"]=="feedback" and e["observation"]["status"]=="available"}
            ans=(f["diagnostic_hypothesis"] or "needs_human") if f else None
            refs_complete=bool(f and reviewed)
            correct=bool(ans in r["acceptable_answers"]) if refs_complete else None
            support=bool(set(r["required_tools"])<=inspected) if refs_complete else None
            latency=[e["receipt"]["latency_s"] for e in received if "latency_s" in e["receipt"]]
            if f and policy=="iterative" and c["kind"] not in excerpts:
                projected=[]
                for event in events:
                    key=event["event"]
                    detail={k:event[k] for k in ("seq","event","digest","tool","observation_sha256",
                        "packet_sha256","choice_count","valid","decision","authority","elapsed_s") if k in event}
                    if key in ("initial","feedback"):
                        detail["observation"]=event["observation"]
                    if key=="decision" and event["authority"]=="model":
                        detail["receipt"]={k:v for k,v in event["receipt"].items() if k in
                            ("exit_code","latency_s","usage","observed_stdout_sha256","model","adapter_error","error")}
                    projected.append(detail)
                excerpts[c["kind"]]={"case_id":c["id"],"policy":"iterative","scope":"sealed_historical_trial",
                                    "steps":projected,"final":f}
            rows.append(dict(case_id=c["id"],group=c["group"],protocol_sha256=sha(canon(lock)),policy=policy,
                 status=state,kind=c["kind"],scope="archived_numeric_evidence",reference_status=r["reference_status"],
                 decision=ans,stop_reason=f["stop_reason"] if f else None,overall_gate_status=f["overall_gate_status"] if f else None,
                 native_removal_qualified=data.get("native_removal_qualified"),fallback_qualified=data.get("fallback_qualified"),
                 observed_tools="|".join(sorted(inspected)),source_sha256=c["artifact_sha256"],
                 selected_support_ids="|".join(f["selected_evidence_ids"]) if f else None,
                 tool_calls=sum(e["event"]=="inspection_request" for e in events),fresh_model_calls=calls,
                 valid_model_decisions=valid,multistep=bool(f and multistep(events)),answer_accepted=correct,
                 required_evidence_observed=support,reviewed_endpoint=(correct and support) if refs_complete else None,
                 appropriate_escalation=correct if refs_complete and ans=="needs_human" else None,
                 mechanically_consistent=mechanical(data,ans),cost_reporting_calls=reported,
                 reported_cost_usd=sum(u.get("cost_usd",0) for u in usage),
                 model_latency_s=sum(latency) if len(latency)==calls else None,
                 input_tokens=sum(u["input_tokens"] for u in usage) if len(usage)==calls and all("input_tokens" in u for u in usage) else None,
                 output_tokens=sum(u["output_tokens"] for u in usage) if len(usage)==calls and all("output_tokens" in u for u in usage) else None))
    out=fresh_dir(a.out);csvout(out/"RICH_PER_CASE.csv",list(rows[0]),rows)
    aggregate=[]
    for policy in POLICIES:
        selected=[r for r in rows if r["policy"]==policy]
        denom=sum(r["reviewed_endpoint"] is not None for r in selected)
        wins=sum(r["reviewed_endpoint"] is True for r in selected)
        aggregate.append(dict(policy=policy,scheduled=len(selected),completed=sum(r["status"]=="COMPLETE" for r in selected),
            reviewed_endpoint_successes=wins,reviewed_endpoint_denominator=denom,
            reviewed_rate=wins/denom if denom else None,unscored=len(selected)-denom,
            fresh_model_calls=sum(r["fresh_model_calls"] for r in selected),tool_calls=sum(r["tool_calls"] for r in selected),
            demonstrated_multistep=sum(r["multistep"] for r in selected),reported_cost_usd=sum(r["reported_cost_usd"] for r in selected),
            cost_reporting_calls=sum(r["cost_reporting_calls"] for r in selected)))
    csvout(out/"RICH_BY_POLICY.csv",list(aggregate[0]),aggregate)
    paired=[]
    for c in cases:
        by={r["policy"]:r for r in rows if r["case_id"]==c["id"]}
        for p,q in combinations(POLICIES,2):
            x,y=by[p],by[q]
            complete=all(t["status"]=="COMPLETE" for t in (x,y))
            scored=complete and all(t["reviewed_endpoint"] is not None for t in (x,y))
            paired.append(dict(case_id=c["id"],group=c["group"],first=p,second=q,complete_pair=complete,
               reviewed_pair=scored,second_minus_first=int(y["reviewed_endpoint"])-int(x["reviewed_endpoint"]) if scored else None,
               tool_difference=y["tool_calls"]-x["tool_calls"] if complete else None,model_call_difference=y["fresh_model_calls"]-x["fresh_model_calls"] if complete else None))
    csvout(out/"RICH_PAIRED.csv",list(paired[0]),paired)
    calls=sum(r["fresh_model_calls"] for r in rows);nr=sum(r["status"]=="NOT_RUN" for r in rows)
    rebuilt={"schema_version":1,"protocol_sha256":sha(canon(lock)),"cases":len(cases),"scheduled":len(rows),
          "completed":sum(r["status"]=="COMPLETE" for r in rows),"not_run":nr,
          "interrupted":sum(r["status"]=="INTERRUPTED" for r in rows),
          "fresh_model_calls":calls,"valid_model_decisions":sum(r["valid_model_decisions"] for r in rows),
          "multistep_traces":sum(r["multistep"] for r in rows),"reviewed_cases":sum(r["reference_status"]=="REVIEWED" for r in byref.values()),
          "unreviewed_cases":sum(r["reference_status"]!="REVIEWED" for r in byref.values()),
          "fully_reported_cost_usd":sum(r["reported_cost_usd"] for r in rows) if all(r["status"]!="INTERRUPTED" for r in rows) and sum(r["cost_reporting_calls"] for r in rows)==calls else None,
          "reference_sha256":lock["reference_sha256"],"prompt_sha256":lock["prompt_sha256"],"code_sha256":lock["code_sha256"]}
    writej(out/"RICH_SUMMARY.json",rebuilt)
    lines=["# Historical rich diagnostic outcomes","",f"Sealed trials {rebuilt['completed']}/{len(rows)}. Owner-reviewed reference cases {rebuilt['reviewed_cases']}/{len(cases)}. Fresh adapter attempts {calls}. Valid model decisions {rebuilt['valid_model_decisions']}. Verified model–tool–feedback–model traces {rebuilt['multistep_traces']}.",""]
    for agg in aggregate:
        lines.append(f"* {agg['policy']}: {agg['reviewed_endpoint_successes']}/{agg['reviewed_endpoint_denominator']} independently reviewed successes, {agg['unscored']} unscored.")
    for c in cases:
        d=read_case_data(work,c)
        if d["kind"]=="qualification":
            lines.extend(["",f"{c['id']} historical v1.11 Q1 receipt {d['gate']}. Native removal qualified {d['native_removal_qualified']}. Fallback qualified {d['fallback_qualified']}. Restart reason {d['restart_reason']}. Gate receipt SHA-256 {d['source_gate']}."])
    lines.extend(["","All comparisons use the same initial evidence and inspection cap. Unreviewed cases provide descriptive arithmetic and trace integrity only. The small retrospective sample is selected by source availability. The technical tracker probe is a component control. Results do not establish physical tracking accuracy, current N25 deployment status or a general agent advantage."])
    exclusive(out/"RICH_FINDINGS.md",("\n".join(lines)+"\n").encode())
    writej(out/"RICH_TRACE_EXCERPTS.json",{"schema_version":1,"protocol_sha256":sha(canon(lock)),
          "selection":"first sealed iterative case of each kind in frozen order","excerpts":excerpts})
    writej(out/"RICH_RESULT_SEAL.json",{"schema_version":1,"protocol_sha256":sha(canon(lock)),
           "files":{p.name:hfile(p) for p in sorted(out.iterdir()) if p.is_file()}})
    print("Rich scorer wrote",out,";",rebuilt["completed"],"of",len(rows),"sealed trials.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("work","reference","out"):p.add_argument("--"+key,type=Path,required=True)
    try:analyze(p.parse_args())
    except (ValueError,TypeError,KeyError,OSError) as e:p.exit(1,"Rich scoring stopped: "+str(e)+"\n")
if __name__=="__main__":main()

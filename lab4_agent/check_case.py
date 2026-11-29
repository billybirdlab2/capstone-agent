#!/usr/bin/env python3
"""Independently follow a specific sealed route to its input and archived outcome."""
import argparse
import hashlib
import json
from pathlib import Path
from study import frozen, invoke, read

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work",type=Path,required=True)
    parser.add_argument("--stage",default="fixed")
    parser.add_argument("--case",required=True)
    parser.add_argument("--policy",required=True)
    args=parser.parse_args();work=args.work;plan=frozen(work)
    manifest=read(work/"runtime/cases.json")
    case=next(c for c in manifest["cases"] if c["id"]==args.case)
    ids=[i for i,pair in enumerate(plan["schedule"][args.stage],1) if pair==[args.case,args.policy]]
    if not ids: raise ValueError("Case/policy is not scheduled for this stage.")
    for i in ids:
        path=work/"runs"/args.stage/f"{i:03d}"
        if not (path/"seal.json").exists():
            print(f"{args.case} {args.stage} trial {i}: missing seal; inspect failure receipt."); continue
        invoke("audit","--run",path,quiet=True)
        f=read(path/"final.json")
        if (f["protocol_sha256"], f["case_id"], f["policy"])!=(plan["lock_sha256"],args.case,args.policy):
            raise ValueError("Run does not match protocol/case/policy.")
        print(args.case,args.stage,args.policy,"mode="+f["mode"],"outcome="+f["outcome"])
        for row in map(json.loads,(path/"steps.jsonl").read_text().splitlines()):
            if row["event"] in ("tool","initial"):
                ref=case["routes"][row["route"]]
                if ref["sha256"]!=row["artifact_sha256"] or ref["sha256"]!=digest(work/"runtime"/ref["file"]):
                    raise ValueError("Observed artifact hash mismatch.")
                print(row["event"],row["route"],row["observation"],row["artifact_sha256"])
            if row["event"]=="decision":print("decision","valid="+str(row["valid"]),"model="+str(row["model_decision"]),row["decision"])
        route=f["selected_route"]
        if route and case["kind"]=="spatial_summary":
            rp=work/"offline_only/archived_counts.json"
            if digest(rp)!=plan["reference_sha256"]:raise ValueError("Scoring reference changed.")
            ref=read(rp)[args.case][route]
            if f["selected_artifact_sha256"]!=ref["artifact_sha256"]:raise ValueError("Selected archive mismatch.")
            print("Independent archive join:",route,"localization",str(ref["loc"])+"/"+str(ref["reviewed"]),
                "category",str(ref["category"])+"/"+str(ref["reviewed"]),"emitted",ref["predictions"])
        print("Fresh calls:",f["model_calls"],"valid model decisions:",f.get("valid_model_decisions"),"additional tools:",f["tool_calls"])

if __name__=="__main__":main()

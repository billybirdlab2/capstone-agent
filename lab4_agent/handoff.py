#!/usr/bin/env python3
"""Create a small local review ZIP containing aggregate tables and redacted step traces."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from study import frozen, invoke, read

TABLES = ("results_by_case.csv","results_by_policy.csv","paired_differences.csv",
          "failure_cases.csv","reliability_trials.csv","resource_usage.csv","run_summary.json")


def dump(data):
    return (json.dumps(data, indent=2, sort_keys=True)+"\n").encode()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",required=True,type=Path)
    p.add_argument("--tables",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    plan=frozen(a.work)
    summary=read(a.tables/"run_summary.json")
    if summary["protocol_sha256"]!=plan["lock_sha256"]:raise ValueError("Tables are for a different protocol.")
    files={s:(a.tables/s).read_bytes() for s in TABLES}
    current=sorted((a.work/"runs").glob("*/*/final.json"))
    rows=list(csv.DictReader(io.StringIO(files["results_by_case.csv"].decode())))
    recorded={r["sha256"] for r in rows if r.get("sha256")}
    if {hashlib.sha256(path.read_bytes()).hexdigest() for path in current}!=recorded:
        raise ValueError("Runs changed since the report. Regenerate tables in a new directory.")
    for path in current:
        r=read(path)
        group=path.parent.parent.name
        if group not in ("smoke","diagnose") and not (group=="fixed" and r["case_id"]=="C03" and r["policy"]=="conditional"):continue
        invoke("audit","--run",path.parent,quiet=True)
        steps=[]
        for line in (path.parent/"steps.jsonl").read_text().splitlines():
            event=json.loads(line)
            entry={k:event[k] for k in ("seq","event","valid","route","action","receipt_sha256","artifact_sha256","execution") if k in event}
            if event["event"]=="decision":
                entry["decision"]=event["decision"] if event["valid"] else None
                entry["live_model_attempt"]=event["model_decision"] and r["mode"]=="fresh"
                entry["reported_model"]=event.get("model_receipt",{}).get("model")
            if event["event"] in ("tool","initial"):
                entry["numeric_observation"]={k:v for k,v in event.get("observation",{}).items()
                    if isinstance(v,(int,float,bool)) or (k=="status" and v in ("available","missing","failed"))}
            steps.append(entry)
        f={k:r.get(k) for k in ("case_id","mode","policy","outcome","stop_reason","selected_route","selected_artifact_sha256",
              "model_calls","valid_model_decisions","tool_calls","protocol_sha256","evidence_scope")}
        files["traces/"+group+"_"+r["case_id"]+"_"+r["policy"]+".json"]=dump({"final":f,"steps":steps})
    files["SHA256SUMS.txt"]="".join(hashlib.sha256(b).hexdigest()+"  "+n+"\n" for n,b in files.items()).encode()
    with ZipFile(a.out,"x",compression=ZIP_DEFLATED) as z:
        for n,b in files.items(): z.writestr(n,b)
    print("Created",a.out,". Review the contents before sharing.")
    print("SHA256:",hashlib.sha256(a.out.read_bytes()).hexdigest())


if __name__=="__main__": main()

#!/usr/bin/env python3
"""Inventory named predicate, ontology and ILP source candidates from a local Git index without executing them."""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ROLE = (("popper", "Popper/learner"), ("predicate","predicate"), ("ontology","ontology"),
        ("relation","relation"), ("safety_rule","rule"), ("citation","literature verifier"),
        ("ilp","learner"), ("bk.pl","background knowledge"), ("exs.pl","examples"), ("bias.pl","bias"))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=Path.home()/"helios-agent")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    repo=a.repo.expanduser().resolve()
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    head=None
    found=[]
    if repo.is_dir():
        env=dict(os.environ,GIT_OPTIONAL_LOCKS="0")
        r=subprocess.run(["git","-C",str(repo),"rev-parse","--verify","HEAD"],env=env,capture_output=True)
        if r.returncode==0 and re.fullmatch(rb"[0-9a-f]{40,64}",r.stdout.strip()):
            head=r.stdout.decode().strip()
            paths=subprocess.check_output(["git","-C",str(repo),"ls-files","-z"],env=env).split(b"\0")
            for raw in paths:
                if not raw:
                    continue
                name=os.fsdecode(raw)
                roles=[title for key,title in ROLE if key in name.lower()]
                if not roles:
                    continue
                f=repo/name
                status="PRESENT"
                sha=None
                if not f.is_file() or f.is_symlink() or repo not in f.resolve().parents:
                    status="UNAVAILABLE"
                elif f.stat().st_size>8_000_000:
                    status="SIZE_NOT_HASHED"
                else:
                    sha=hashlib.sha256(f.read_bytes()).hexdigest()
                found.append([name,", ".join(roles),status,sha])
    with (a.out/"PRIVATE_CANDIDATES.csv").open("x",newline="",encoding="utf-8") as stream:
        writer=csv.writer(stream)
        writer.writerow(["tracked_path","name_based_role","local_status","working_file_sha256"])
        writer.writerows(found)
    data={"state":"INVENTORIED" if head else "REPO_UNAVAILABLE","research_commit":head,
          "named_candidates":len(found),"source_labels_reviewed":False,"verified_predicates":None,
          "learner_executed":False,"eligible_for_verified_predicate_learner":False}
    (a.out/"PREDICATE_STATUS.json").write_text(json.dumps(data,indent=2)+"\n")
    (a.out/"PREDICATE_ILP_STATUS.md").write_text(
        "# Predicate and ILP evidence\n\nLocal Git inventory status: "+data["state"]+".\n\n"+
        str(len(found))+" tracked paths matched the declared name filter. Inspect the private table for original paths and byte digests. "+
        "A filename does not establish that a predicate is verified, that Popper runs, that human labels are independent, or that a rule generalizes. "+
        "Supply the learner revision, reviewed relation examples, split, settings and independent held-out rule evaluation to advance this milestone. "+
        "The count-study exports structurally checked facts only.\n",encoding="utf-8")
    print(a.out/"PREDICATE_ILP_STATUS.md")
if __name__=="__main__":
    os.umask(0o077)
    main()

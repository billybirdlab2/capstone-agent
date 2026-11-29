#!/usr/bin/env python3
"""Preview or install the code-only course extension in the existing Lab 4 worktree. No Git staging or push."""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path
from lab4 import ROOT, KIT, EXT, STATE, latest_snapshot, need, read, verify_kit

README = """## Lab Report 4 grounding diagnostics

The bounded agent compares source-grounding routes and investigates historical tracking diagnostics. The complete run instructions are in [the operator guide](lab4_agent/course_v2/START_HERE.md). The private research study requires separately authorized archives and the qualified v1.2 package.

From this worktree:

```sh
export ME295_QUALIFIED_KIT="$HOME/Downloads/ME295_Lab4_Execution_Kit_v1_2"
python3 lab4_agent/course_v2/lab4.py test
python3 lab4_agent/course_v2/lab4.py status
```

The deterministic tests include synthetic fixtures for public reproduction. Private research runs require the original evidence files and frozen protocol. The decision model sees only approved projections.
"""
IGNORE = """# ME295 private study outputs
/lab4-private/
/lab4_agent/course_v2/private/
/lab4_agent/course_v2/snapshots/
/lab4_agent/course_v2/study/
/lab4_agent/course_v2/ME295_Lab4_Execution_Kit_v1_2/
**/offline_only/
**/DEMO_PRIVATE.html
**/LOCAL_TRACE_VIEWER.html
**/ME295_Lab4_Return_*.zip
**/reference_review_completed.csv
**/__pycache__/
"""
def named_sources():
    manifest = (ROOT/"SHA256SUMS.txt").read_text().splitlines()
    names = [line.split("  ",1)[1] for line in manifest]
    return [n for n in names if n in ("lab4.py","START_HERE.md","course_repo.py","owner_check.py") or
            n.startswith(("extension/","tests/"))]

def candidate_files(out):
    need(out.is_dir(),"Build the candidate with lab4.py collect first.")
    return {n:out/n for n in ("READINESS.md","DATA_POLICY.md","LIMITS.md","CHANGELOG.md")}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state",type=Path,default=STATE)
    p.add_argument("--repo",type=Path,default=Path.home()/"ME295/capstone-agent")
    p.add_argument("--worktree",type=Path,default=Path.home()/"ME295/capstone-agent-lab4")
    p.add_argument("--apply",action="store_true",help="Apply the listed local changes after review.")
    a=p.parse_args()
    verify_kit()
    snap=latest_snapshot(a.state)
    base=a.worktree.expanduser().absolute()
    repo=a.repo.expanduser().absolute()
    names=named_sources()
    note=read(snap/"RETURN_STATUS.json")
    log=("## Lab Report 4 evidence update\n\nSnapshot "+note["collected_utc"]+"; primary trial states "+
         ", ".join(f"{k} {v}" for k,v in sorted(note["count_statuses"].items()))+
         ". Reviewed claims require the matching independent audit and human verification. "+
         "Remaining work includes semantic predicate and held-out rule evaluation.\n")
    relative=Path("lab4_agent/course_v2")
    changes={str(relative/name):(ROOT/name).read_bytes() for name in names}
    idx="".join(hashlib.sha256(changes[str(relative/n)]).hexdigest()+"  "+n+"\n" for n in sorted(names))
    changes[str(relative/"SHA256SUMS.txt")]=idx.encode()
    changes["lab4_agent/engine/test_transport.py"]=(KIT/"engine/test_transport.py").read_bytes()
    changes["lab4_agent/transport_check.py"]=(KIT/"transport_check.py").read_bytes()
    for n,path in candidate_files(snap/"submission-candidate").items():
        need(path.is_file(),"Generated candidate document unavailable: "+n)
        changes[n]=path.read_bytes()
    print("Isolated target:",base)
    print("Underlying v1.2 installer verifies ancestry and copies its explicit source list.")
    print("Additional files for local review:\n"+"\n".join(sorted(changes)))
    print("Root README.md, LOG.md and .gitignore receive the documented Lab 4 sections.")
    if not a.apply:
        print("Preview only. To install this local set after reviewing it, add --apply.")
        return
    subprocess.run([sys.executable,str(KIT/"install_course.py"),"--repo",str(repo),"--worktree",str(base)],check=True)
    append_bases={}
    for name, content in (("README.md",README),("LOG.md",log),(".gitignore",IGNORE)):
        file=base/name
        need(not file.is_symlink(),"Symlink at root document "+name)
        old=file.read_bytes() if file.exists() else b""
        if content.strip() not in old.decode("utf-8"):
            append_bases[name]=old
            separator=b"" if not old or old.endswith(b"\n\n") else b"\n" if old.endswith(b"\n") else b"\n\n"
            changes[name]=old+separator+content.encode("utf-8")
    for name,blob in changes.items():
        path=base/name
        need(base.resolve() in path.resolve().parents and all(not f.is_symlink() for f in [path,*path.parents]),
             "Symlink or unsafe destination: "+name)
        if name not in ("README.md","LOG.md",".gitignore") and path.exists():
            need(path.is_file() and path.read_bytes()==blob,"Different existing "+name+
                 "; reconcile the two versions in the worktree before applying. No differing file was overwritten.")
    for name,blob in changes.items():
        path=base/name
        if path.exists() and path.read_bytes()==blob:
            continue
        path.parent.mkdir(parents=True,exist_ok=True)
        if path.exists():
            with path.open("ab") as stream:
                old=path.read_bytes()
                need(name in append_bases and old==append_bases[name],"Concurrent document edit: "+name)
                stream.write(blob[len(old):])
        else:
            with path.open("xb") as stream: stream.write(blob)
    subprocess.run(["git","-C",str(base),"diff","--check"],check=True)
    subprocess.run(["git","-C",str(base),"status","--short","--branch"],check=True)
    print("Review the working tree. No files were staged, committed or pushed.")

if __name__=="__main__":
    try: main()
    except (OSError,ValueError,subprocess.CalledProcessError) as e:
        sys.exit(str(e))

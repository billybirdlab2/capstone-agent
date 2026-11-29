#!/usr/bin/env python3
"""Record the student's actual checks for the latest snapshot and construct a ready-to-run export command."""
import argparse
import datetime
import json
import os
import re
import shlex
import sys
from pathlib import Path
from lab4 import STATE, digest, get_config, latest_snapshot, need, save, stamp

QUESTIONS = [
    ("reviewed_positive_negative_escalation","Did you inspect source evidence for a positive, a weak and an escalation case?"),
    ("checked_independent_scores","Did you independently check the selected artifact and matching-count denominator?"),
    ("checked_privacy","Did you review the candidate and return contents and verify authorization for sharing?"),
    ("confirmed_ai_declaration","Did you verify that the AI-use declaration accurately describes your work and the model's role?"),
    ("verified_staff_access","Did you verify that course staff can access the reported repository revision?"),
    ("reviewed_codegrade_instructions","Did you check the actual Lab 4 instructions and listed deliverables in CodeGrade?"),
    ("verified_template_fields","Did you map the finished report and demonstration into both official templates?"),
    ("checked_rendered_pages_slides","Did you visually check every rendered page and slide in the formatted submission?")
]
FINAL_DOCS=["Lab_Report_4_Welch_FINAL.pdf","Lab_Report_4_Welch_FINAL.docx","Lab4_demo_slides_FINAL.pptx"]

def ask_yes(question):
    while True:
        result=input(question+" [y/N] ").strip().lower()
        if result in ("y","yes"):return True
        if result in ("","n","no"):return False
        print("Enter y for a check you completed, or press Return to record it as outstanding.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--state",type=Path,default=STATE)
    p.add_argument("--report-template",type=Path)
    p.add_argument("--demo-template",type=Path)
    p.add_argument("--formatted",type=Path)
    p.add_argument("--mast-review",type=Path)
    p.add_argument("--n25-status",type=Path)
    a=p.parse_args()
    conf,_=get_config(a.state)
    snap=latest_snapshot(a.state)
    print("Current study:",conf["locked"])
    print("Read the actual case outputs first:",snap/"CASE_CHECKS.txt")
    print("Open the candidate files:",snap/"submission-candidate")
    reviewer=input("Enter your review name, or leave blank to exit without a signature: ").strip()
    if not reviewer:return
    need(re.fullmatch(r"[A-Za-z][A-Za-z .’'-]{0,62}",reviewer),"Use a name or approved review alias of 1–63 letters, spaces, apostrophes or hyphens.")
    obj={k:ask_yes(q) for k,q in QUESTIONS}
    url=input("Published GitHub branch/repository URL, or Return if outstanding: ").strip()
    rev=input("Verified 40-character pushed Git hash, or Return if outstanding: ").strip()
    need(not url or re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/tree/[A-Za-z0-9_./-]+)?",url),"Invalid GitHub branch/repository URL.")
    need(not rev or re.fullmatch("[a-f0-9]{40}",rev),"Invalid Git revision.")
    obj.update(reviewer=reviewer,review_date=datetime.date.today().isoformat(),
               protocol_sha256=conf["locked"],repository_url=url,code_commit=rev,templates={},approved_documents={})
    cmd=["python3","lab4.py","collect","--state",str(a.state.resolve()),"--reveal"]
    if a.report_template or a.demo_template:
        need(a.report_template and a.demo_template,"Supply both official template files.")
        files=[a.report_template.resolve(),a.demo_template.resolve()]
        need(files[0].parent==files[1].parent and files[0]!=files[1],"Put the two distinct official templates in the same folder.")
        for role,file in zip(("report","demo"),files):
            need(file.is_file(),"Missing supplied template.")
            obj["templates"][role]=digest(file)
        cmd+=["--templates",str(files[0].parent)]
    if a.formatted:
        need(all(obj[k] for k in ("checked_privacy","checked_rendered_pages_slides","verified_template_fields")),"Final formatted files require the corresponding completed checks.")
        for name in FINAL_DOCS:
            src=a.formatted/name
            need(src.is_file() and not src.is_symlink(),"Missing final formatted file: "+name)
            obj["approved_documents"][name]=digest(src)
        cmd+=["--formatted",str(a.formatted.resolve())]
    for opt,file in (("--mast-review",a.mast_review),("--n25-status",a.n25_status)):
        if file:
            need(file.is_file(),"Missing supplied review input: "+str(file))
            cmd+=[opt,str(file.resolve())]
    notes={}
    for name in ("C01","C03","C09","richer case, if reviewed"):
        notes[name]=input(name+" — What record, metric or image did you check, and what did you find? Return if unchecked: ").strip()
    print(json.dumps(obj,indent=2))
    if not ask_yes("Save this dated account as your actual review?"):return
    dst=a.state/"owner-reviews"/stamp()
    dst.mkdir(mode=0o700,parents=True)
    save(dst/"owner-review.json",obj)
    save(dst/"case-notes-private.json",{k:v for k,v in notes.items() if v})
    cmd+=["--owner-review",str((dst/"owner-review.json").resolve())]
    print("Your case notes are private:",dst/"case-notes-private.json")
    print("For the report, send any checked observations in your own words after reviewing them.")
    print("Make the updated results ZIP with this exact command:")
    print(" ".join(shlex.quote(x) for x in cmd))
if __name__=="__main__":
    os.umask(0o077)
    try: main()
    except (OSError,ValueError,KeyError,EOFError) as exc: sys.exit(str(exc))

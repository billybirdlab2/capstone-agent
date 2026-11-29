#!/usr/bin/env python3
"""Recover authentic historical cases locally, project only reviewed fields, and bind private references."""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from zipfile import ZipFile, BadZipFile

from rich_common import (REGISTRY, RELEASE_DIGEST, V18_DIGEST, canon, csvout, digest, exclusive,
    fresh_dir, hfile, load_kit, readj, require, sha, strict_load, validate_data, writej)

FIELDS = ["case_id","group","kind","question","source_digest","source_scope","allowed_answers",
          "allowed_tools","reference_status","reviewer_id","review_date","inspected","acceptable_answers",
          "required_tools","abstention_rule","limitations","disclosure_approved"]
INV_FIELDS = ["role","path","available","sha256","revision","schema","scene","split","frame_cutoff",
              "access","gold_derived","runtime_use"]

def source(role, p, rev, schema, usage, gold="unknown"):
    available = p is not None and p.is_file()
    return dict(role=role, path=str(p.expanduser().resolve()) if p else "", available=available,
        sha256=hfile(p) if available else "", revision=rev, schema=schema, runtime_use=usage,
        scene="", split="", frame_cutoff="", access="owner-supplied local read-only source", gold_derived=gold)

def availability(rows):
    by = {r["role"]: r for r in rows}
    q = by["qualification"]["sha256"] == RELEASE_DIGEST
    v = by["v18"]["sha256"] == V18_DIGEST
    return ("# Rich case availability\n\n"
        + ("Authenticated historical v1.11 Q1 and six component receipts are available in the v1.12 distribution.\n\n" if q else "Historical Q1 recovery blocked. Supply the original v1.12 release ZIP.\n\n")
        + ("Authenticated v1.8 viewer and numerical tables support paired three-frame saved-window observations. The independent tracker API smoke provides a component control for differentiating active registration from reported visibility. Its scene is excluded from the other temporal cases.\n\n" if v else "Temporal cases blocked. Supply the pinned original N25_DIAGNOSTICS(5).zip.\n\n")
        + "Included measurements are archived numeric receipts. Legacy v1.8 transaction commit status is unknown. Missing frames have unknown masks. Source mask hashes in the technical probe identify referenced masks; their bytes and physical correctness have not been validated.\n\n"
        + "No raw N24 candidate geometry, phrase maps, association, lifecycle or contemporary N25 stream has passed an implemented research adapter. Named candidates in the private inventory require original schema, permissions and independent joins before use. A present current-status receipt is inventory only. Gold-derived summaries are excluded.\n\n"
        + "Selection order was fixed from provenance: historical qualification, first technical paired tracker trial, then one first-window paired lane record per other development scene in sorted source ID order. The qualification and the component control may use the same underlying source clip and are not independent replications.\n")

def inspect(a):
    require(not (a.n25_status and a.no_current_n25), "Choose a single current-status option")
    diagnostics = a.diagnostics or (a.n25_release.parent / "N25_DIAGNOSTICS(5).zip")
    rows = [source("qualification", a.n25_release, "v1.11 / v1.12 distribution", "Q1/progress/probes", "numeric", "no"),
            source("v18", diagnostics, "v1.8", "viewer/per-frame and technical API receipts", "numeric", "no"),
            source("lab3", a.lab3, "Lab 3", "original support archive", "inventory only", "mixed"),
            source("current_status", a.n25_status, "as reported", "recover.py observer", "inventory only")]
    for base in [a.research_root] + (a.source_root or []):
        if not base or not base.is_dir():
            continue
        for pat in ("qualification/Q?.json","qualification/STRESS_Q2_REPORT.json","SMOKE.json","STATUS.json",
                    "numerical/RESOURCE_POLICY_REPORT.json","raw/dev/*/*/RAW.json.gz",
                    "analysis/dev/*/*/SELECTIONS.json.gz","raw/heldout/*/*/RAW.json.gz",
                    "analysis/heldout/*/*/SELECTIONS.json.gz"):
            for p in sorted(base.glob(pat)):
                if p.is_file() and base.resolve() in p.resolve().parents:
                    rows.append(source("additional", p, "unverified", pat, "inventory only"))
    for r in rows:
        if r["available"] and r["role"] in ("qualification","v18"):
            required = RELEASE_DIGEST if r["role"]=="qualification" else V18_DIGEST
            require(r["sha256"]==required, "Unexpected archive SHA for " + r["role"])
    out = fresh_dir(a.out)
    csvout(out/"SOURCE_INVENTORY.csv", INV_FIELDS, rows)
    writej(out/"inventory.json", dict(schema_version=1,kit=str(a.kit.resolve()),sources=rows))
    exclusive(out/"CASE_AVAILABILITY.md", availability(rows).encode())
    print(out/"CASE_AVAILABILITY.md")

def qcase(kit,path):
    p = load_kit(kit,"n25_probe.py").inspect(path)
    reason = p["restart_reason"]
    out = {"kind":"qualification", "gate":p["gate_status"],"native_removal_qualified":p["native_removal_qualified"],
           "fallback_qualified":p["fallback_qualified"],"source_gate":p["gate_receipt_sha256"],
           "source_progress":p["progress_receipt_sha256"],"restart_reason":"boundary_reproduction"
                if reason == "ContractError('In-process rollover failed boundary reproduction')" else ("other" if reason else "unreported"),
           "probes":p["probes"],"restart_steps":p["restart_steps"]}
    return "Q1","v1.11","Retrospective numeric Q1/progress/remove/restart receipts; independent mask bytes unavailable",out

def temporal_cases(kit,path):
    mod = load_kit(kit,"historical/summarize_n25_v18.py")
    with ZipFile(path) as z:
        manifest = strict_load(z.read("BUNDLE_MANIFEST.json"))
        _, windows, provenance = mod.extract(z,manifest)
        viewer = strict_load(mod.read_member(z, manifest, "run/export/viewer/viewer_manifest.json"))
        scenes = sorted(s["scene_id"] for s in viewer["scenes"])
        technical = "clip_8030a2384a94ef3c48b0"
        smoke_group = "S%02d" % (scenes.index(technical)+1)
        lanes, hashes = {}, []
        for pipeline, branch in mod.BRANCHES.items():
            prefix = "run/smoke_real/{}/audit/technical_tracker/{}/{}/trials/00/".format(technical,pipeline,technical)
            def members(name):
                key = prefix + name
                hashes.append(manifest[key]["sha256"])
                return [strict_load(l) for l in mod.read_member(z,manifest,key).splitlines()]
            src = members("frames.jsonl")
            init = members("initializations.jsonl")
            require(all(i["gold_used"] is False and i["event"]=="initialize" for i in init), "Invalid technical init")
            initialized = {i["frame_index"] for i in init}
            rows = []
            for f in src[:3]:
                require(f["gold_used"] is False and all(c["requested_frame"] <= c["allowed_current_frame"]
                      <= f["frame_index"] for c in f["causal_access"]), "Noncausal or mislabeled technical record")
                require(all(type(x["native_registration_active"]) is bool and x["track_status"] in ("visible","no_mask") for x in f["objects"]), "Unknown native object state")
                visible = [x for x in f["objects"] if x["track_status"]=="visible"]
                require(all(digest(x["track_mask_sha256"]) for x in visible), "Missing reported mask provenance")
                rows.append(dict(index=f["frame_index"],native_index=f["source_frame_index"],pts_s=f["pts_s"],
                    frame_sha256=f["source_frame_sha256"],refresh=f["frame_index"] in initialized,saved=True,visible=len(visible),active=sum(x["native_registration_active"] for x in f["objects"])))
            lanes[branch] = rows
        yield smoke_group, "v1.8 technical API smoke", "Two technical branches; trial 00 first three source frames; counts of active native registrations and reported visible objects with mask digests. No mask bytes or cohort success inferred.", dict(kind="technical_window",lanes=lanes,source_hashes=sorted(hashes))
    groups = defaultdict(lambda:defaultdict(list))
    for row in windows:
        groups[row["scene"]][row["branch"]].append(dict(index=row["local_frame_index"],
              native_index=row["native_source_frame_index"],pts_s=float(row["native_pts_s"]),
              frame_sha256=row["source_frame_sha256"],refresh=bool(row["is_refresh"]),saved=row["saved"]==1,
              visible=row["visible_mask_count"]))
    for group in sorted(groups):
        if group != smoke_group:
            yield group,"v1.8 development","First refresh and next two saved frames of both branches; numerical/viewer join; transaction commit unknown.",dict(kind="saved_window",lanes=groups[group],
                 source_hashes=[provenance["archive_member_hashes"][k] for k in ("run/numerical/per_frame.csv","run/export/viewer/viewer_manifest.json")])

def prepare(a):
    require(1 <= a.max_cases <= 5, "Use 1 through 5 distinct records")
    inventory = readj(a.inventory/"inventory.json")
    rows = inventory["sources"]
    kit = Path(inventory["kit"])
    pool = []
    origins = {}
    for r in rows:
        if not r["available"] or r["role"] not in ("qualification", "v18"):
            continue
        p = Path(r["path"])
        pinned = RELEASE_DIGEST if r["role"]=="qualification" else V18_DIGEST
        require(hfile(p)==r["sha256"]==pinned, "Source changed after inspection")
        new = [qcase(kit,p)] if r["role"]=="qualification" else list(temporal_cases(kit,p))
        if r["role"]=="v18":
            with ZipFile(p) as archive:
                viewer=strict_load(archive.read("run/export/viewer/viewer_manifest.json"))
                names=sorted(x["scene_id"] for x in viewer["scenes"])
        for group,revision,scope,data in new:
            validate_data(data)
            entry={"archive":str(p),"sha256":pinned}
            if data["kind"]=="qualification":
                entry["archive_directory"]="N25_Repaired_Full_Run_v1_12/evidence/v112_q1_failure/"
                entry["receipts"]=["Q1.json","Q1_PROGRESS.json"]+[f"{q['mode']}_{q['capacity']:02}_0_result.json" for q in data["probes"]]
                entry["receipt_sha256"]=[data["source_gate"],data["source_progress"]]+[q["source_sha256"] for q in data["probes"]]
            else:
                scene=names[int(group[1:])-1]
                entry["scene"]=scene
                entry["branches"]={"A":"sam3_text_sam31","B":"owl_sam3_sam31"}
                entry["scope_indices"]=[f["index"] for f in data["lanes"]["A"]]
                entry["cutoff_pts_s"]=data["lanes"]["A"][-1]["pts_s"]
                if data["kind"]=="technical_window":
                    entry["receipts"]=[f"run/smoke_real/{scene}/audit/technical_tracker/{lane}/{scene}/trials/00/{file}"
                        for lane in entry["branches"].values() for file in ("frames.jsonl","initializations.jsonl")]
                else:
                    entry["receipts"]=["run/numerical/per_frame.csv","run/export/viewer/viewer_manifest.json"]
                entry["source_hashes"]=data["source_hashes"]
            origins[(data["kind"],group)] = entry
        require(hfile(p)==pinned,"Source changed while extracting")
        pool.extend(new)
    out = fresh_dir(a.out)
    exclusive(out/"CASE_AVAILABILITY.md", availability(rows).encode())
    require(pool, "No supported source records. Read CASE_AVAILABILITY.md")
    off = fresh_dir(out/"offline_only")
    cases, sheet, private = [], [], {}
    for n,(group,revision,scope,data) in enumerate(pool[:a.max_cases],1):
        cid = "R%02d" % n
        artifact = out/"runtime"/"artifacts"/(cid+".json")
        writej(artifact,data)
        kind = data["kind"]
        c = dict(id=cid,group=group,kind=kind,revision=revision,split="retrospective",
                 artifact_sha256=hfile(artifact))
        cases.append(c)
        private[cid] = dict(origins[(kind,group)], artifact_sha256=c["artifact_sha256"],scope=scope)
        reg = REGISTRY[kind]
        sheet.append(dict(case_id=cid, group=group,kind=kind,question=reg["question"],
              source_digest=c["artifact_sha256"],source_scope=scope,
              allowed_answers="|".join(list(reg["hypotheses"])+["needs_human"]),allowed_tools="|".join(reg["tools"])))
    writej(out/"runtime"/"cases.json",cases)
    writej(off/"source_map.json",private)
    csvout(off/"reference_review_template.csv",FIELDS,sheet)
    exclusive(out/"PROTOCOL_DRAFT.md", ("# Rich protocol draft\n\nCases "+", ".join(c["id"] for c in cases)+
        ". Two inspections per policy by default. Fixed checklist, single model inspection then deterministic interpretation, and iterative model feedback. Inspect the private worksheet and runtime projection before authorizing use.\n").encode())
    print("Prepared",len(cases),"records. Private worksheet:",off/"reference_review_template.csv")

def review_import(a):
    off = a.work/"offline_only"
    cases = readj(a.work/"runtime"/"cases.json")
    with (off/"reference_review_template.csv").open(newline="") as f:
        original = list(csv.DictReader(f))
    with a.worksheet.open(newline="",encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        require(rd.fieldnames==FIELDS, "Retain the worksheet column header")
        rows = list(rd)
        require(all(None not in r and None not in r.values() for r in rows),"Worksheet row width differs from header")
    require(len(rows)==len(cases) and len(original)==len(cases), "Complete one row per scheduled case")
    reviewed = []
    for c,base,row in zip(cases,original,rows):
        require(all(row[k]==base[k] for k in FIELDS[:8]) and c["id"]==row["case_id"]
               and c["artifact_sha256"]==row["source_digest"], "Source/schedule columns were altered")
        require(row["disclosure_approved"]=="YES", "Enter YES only after inspecting the runtime projection")
        require(row["reference_status"] in ("REVIEWED","UNREVIEWED") and row["reviewer_id"].strip()
                and row["inspected"].strip() and row["limitations"].strip(),"Review status, reviewer, scope and limitations required")
        require(date.fromisoformat(row["review_date"]) <= date.today(),"Future review date")
        answers = [x.strip() for x in row["acceptable_answers"].split("|") if x.strip()]
        support = [x.strip() for x in row["required_tools"].split("|") if x.strip()]
        if row["reference_status"] == "REVIEWED":
            require(answers and set(answers) <= set(base["allowed_answers"].split("|"))
                    and set(support) <= set(base["allowed_tools"].split("|")) and row["abstention_rule"].strip(),
                    "Reviewed row needs finite permitted answers, valid support and abstention rule")
            require(support or answers==["needs_human"],"A positive reference must identify its required inspection(s)")
        else:
            require(not answers and not support, "Unreviewed answers/support must stay blank")
        reviewed.append(dict(case_id=c["id"],artifact_sha256=c["artifact_sha256"],approved=True,
               reviewer=row["reviewer_id"],date=row["review_date"],reference_status=row["reference_status"],
               acceptable_answers=answers,required_tools=support,abstention_rule=row["abstention_rule"],
               inspected=row["inspected"],limitations=row["limitations"]))
    writej(off/"reviewed_reference.json",dict(schema_version=1,cases=reviewed,manifest_sha256=hfile(a.work/"runtime"/"cases.json")))
    print(off/"reviewed_reference.json")


def review_evidence(a):
    """Print original receipt fields only, without loading decisions or suggested answers."""
    import io
    mapping = readj(a.work/"offline_only"/"source_map.json")
    cases = readj(a.work/"runtime"/"cases.json")
    selected = [c for c in cases if a.case is None or c["id"]==a.case]
    require(selected, "Case absent from prepared manifest")
    verified_archives={}
    for c in selected:
        origin=mapping[c["id"]]
        p=Path(origin["archive"])
        if p not in verified_archives:
            verified_archives[p]=hfile(p)
        require(verified_archives[p]==origin["sha256"] and origin["sha256"] in (RELEASE_DIGEST,V18_DIGEST),
                "Source digest changed")
        print("\n",c["id"],c["revision"],REGISTRY[c["kind"]]["question"],sep=" | ")
        with ZipFile(p) as src:
            if c["kind"]=="qualification":
                for k,expected in zip(origin["receipts"],origin["receipt_sha256"]):
                    raw=src.read(origin["archive_directory"]+k)
                    require(sha(raw)==expected,"Source receipt digest differs")
                    record=strict_load(raw)
                    fields=("status","native_removal_qualified","fallback_qualified","mode","capacity","reason")
                    if k=="Q1_PROGRESS.json":
                        print(k, "recorded measurements",len(record["measured"]))
                    else:
                        print(k,{field:record[field] for field in fields if field in record})
            elif c["kind"]=="technical_window":
                manifest=strict_load(src.read("BUNDLE_MANIFEST.json"))
                for k in origin["receipts"]:
                    raw=src.read(k)
                    require(sha(raw)==manifest[k]["sha256"] and manifest[k]["sha256"] in origin["source_hashes"],
                            "Unverified source receipt")
                    records=[strict_load(l) for l in raw.splitlines()]
                    lane=next(b for b,v in origin["branches"].items() if ("/"+v+"/") in k)
                    for f in records:
                        if f["frame_index"] not in origin["scope_indices"]:continue
                        if k.endswith("/frames.jsonl"):
                            print("lane",lane,"frame",f["frame_index"],"PTS",f["pts_s"],"object states",
                                  [(o["native_registration_active"],o["track_status"],bool(o["track_mask_sha256"])) for o in f["objects"]])
                        else:
                            print("lane",lane,"initialization",f["frame_index"],f["event"])
            else:
                numerical,viewer=origin["receipts"]
                raw=src.read(numerical);view=src.read(viewer)
                require([sha(raw),sha(view)]==origin["source_hashes"],"Viewer/numerical receipts changed")
                scenes=[x for x in strict_load(view)["scenes"] if x["scene_id"]==origin["scene"]]
                require(len(scenes)==1,"Original scene identity ambiguous")
                refresh=set(scenes[0]["refresh_indices"])
                rows=csv.DictReader(io.StringIO(raw.decode()))
                for row in rows:
                    idx=int(row["frame_index"])
                    if row["scene_id"]!=origin["scene"] or idx not in origin["scope_indices"]:continue
                    print("lane",row["pipeline"],"frame",idx,"PTS",row["pts_s"],"refresh",idx in refresh,
                          "saved row status",row["status"],"reported visible_masks",row["visible_masks"])

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="cmd",required=True)
    i=sub.add_parser("inspect")
    for name in ("kit","research-root","source-root","lab3","n25-release","diagnostics","n25-status","out"):
        i.add_argument("--"+name,type=Path,action="append" if name=="source-root" else "store",
                       required=name in ("kit","lab3","n25-release","out"))
    i.add_argument("--no-current-n25",action="store_true")
    p=sub.add_parser("prepare")
    p.add_argument("--inventory",required=True,type=Path)
    p.add_argument("--max-cases",type=int,default=5)
    p.add_argument("--out",required=True,type=Path)
    r=sub.add_parser("review-import")
    r.add_argument("--work",required=True,type=Path)
    r.add_argument("--worksheet",required=True,type=Path)
    v=sub.add_parser("review-evidence",help="Print original numeric records for blind local review without model decisions")
    v.add_argument("--work",required=True,type=Path)
    v.add_argument("--case",help="One prepared case ID, or omit for all")
    a=cli.parse_args()
    try:
        {"inspect":inspect,"prepare":prepare,"review-import":review_import,"review-evidence":review_evidence}[a.cmd](a)
    except (ValueError,TypeError,KeyError,OSError,BadZipFile) as exc:
        cli.exit(1,"Rich source operation stopped: "+str(exc)+"\n")
if __name__=="__main__":
    main()

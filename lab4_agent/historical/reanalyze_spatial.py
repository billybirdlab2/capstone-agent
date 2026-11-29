#!/usr/bin/env python3
"""Recompute historical development-only comparisons from two pinned archives."""
import argparse
import csv
import hashlib
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

SOURCE_SHA = "502274aacbc211f6d4902acdacdef1bea3f35dad93fa1898e13ff984e2715722"
CSV_SHA = "f505e659f830845dcb360675f60c18483becebd5d01b1ac0ca4052d017548e67"
SUPPORT_SHA = "32ddab0dde01ffe787bb79c14fc092f34ee7c60c1785a1715a5c7e2ada504c76"
ROUTES = ("native", "sam", "dino")
PREFIX = "Supporting_Materials/lab3_route_demo/"
PROTOCOL_SHA = "bed1375ca2a679abe31b4b2b2220325149fe9a9f847360a92df45cfa8f9226a4"


def verify(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Source digest differs from the pinned input")
    return data


def read_sources(source, submission):
    with zipfile.ZipFile(io.BytesIO(verify(submission.read_bytes(), SUPPORT_SHA))) as archive:
        catalog = json.loads(archive.read(PREFIX + "route_data/public/cases.json"))
        recorded = json.loads(archive.read(PREFIX + "evidence/route/transcript.json"))
    with zipfile.ZipFile(io.BytesIO(verify(source.read_bytes(), SOURCE_SHA))) as archive:
        csv_bytes = verify(archive.read("frame_outcomes.csv"), CSV_SHA)
    tag = {layer: name for name, layer in catalog["lanes"].items()}
    frames = defaultdict(dict)
    for row in csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig"))):
        if row["split"] != "development" or row["coverage_state"] != "DONE" or row["layer"] not in tag:
            continue
        key = (row["scene"], int(row["gold_frame"]), row["video_id"], int(row["video_frame"]))
        route = tag[row["layer"]]
        if route in frames[key]:
            raise ValueError("Duplicate eligible frame/lane")
        frames[key][route] = row
    sample = {cid: (v["scene"], v["review_frame"], v["video_id"], v["video_frame"])
              for cid, v in catalog["cases"].items()}
    baseline_keys = set(sample.values())
    common = sorted(k for k, v in frames.items() if set(v) == set(ROUTES))
    if len(common) != 39 or len(baseline_keys) != 8 or not baseline_keys.issubset(common):
        raise ValueError("Unexpected common-coverage cohort")
    groups = [("lab3_eight", sample), ("remaining_development", {
        f"D{i:02d}": k for i, k in enumerate((k for k in common if k not in baseline_keys), 1)
    })]
    return frames, groups, {r["case"]: r["choice"] for r in recorded}


def fixed_choices(rows):
    return {
        "always_native": "native", "always_sam2": "sam", "always_dino_sam2": "dino",
        "sam2_unless_native_empty": "dino" if int(rows["native"]["predictions"]) == 0 else "sam",
    }


def summarize(frames, groups, recorded, output):
    committed = {(group, cid): fixed_choices(frames[key]) for group, cases in groups for cid, key in cases.items()}
    for cid, route in recorded.items():
        committed["lab3_eight", cid]["recorded_lab3"] = route
    per_case, aggregate, paired, cohorts = [], [], [], {}
    for group, cases in groups:
        scene_ids = {key[0] for key in cases.values()}
        cohorts[group] = {"frames": len(cases), "scenes": len(scene_ids),
                          "scene_overlap_with_lab3": len(scene_ids & {key[0] for key in groups[0][1].values()})}
        totals = defaultdict(Counter)
        signs = defaultdict(Counter)
        for cid, key in cases.items():
            rows = frames[key]
            gold = {int(row["gold_objects"]) for row in rows.values()}
            if len(gold) != 1:
                raise ValueError("Reference denominator differs between lanes")
            for current in rows.values():
                if int(current["tp"]) + int(current["fn"]) != int(current["gold_objects"]):
                    raise ValueError("Invalid reference partition")
            choices = committed[group, cid].copy()
            choices["offline_oracle_loc"] = max(ROUTES, key=lambda k: int(rows[k]["tp"]))
            choices["offline_oracle_cat"] = max(ROUTES, key=lambda k: int(rows[k]["category_aware_tp"]))
            for policy, route in choices.items():
                row = rows[route]
                count = {"localization_matches": int(row["tp"]), "category_matches": int(row["category_aware_tp"]),
                         "reviewed_objects": int(row["gold_objects"]), "emitted_predictions": int(row["predictions"])}
                totals[policy].update(count)
                per_case.append(dict(cohort=group, case_id=cid, policy=policy, route=route, **count))
            conditional = rows[choices["sam2_unless_native_empty"]]
            for base in ("always_sam2", "always_native"):
                for label, field in (("localization", "tp"), ("category", "category_aware_tp")):
                    delta = int(conditional[field]) - int(rows[choices[base]][field])
                    signs[base, label]["better" if delta > 0 else "worse" if delta < 0 else "tie"] += 1
        for policy, count in totals.items():
            aggregate.append(dict(cohort=group, policy=policy, cases=len(cases), **count))
        for (baseline, metric), by_sign in signs.items():
            paired.append(dict(cohort=group, policy="sam2_unless_native_empty", baseline=baseline,
                               metric=metric, better=by_sign["better"], tie=by_sign["tie"], worse=by_sign["worse"]))
    output.mkdir(exist_ok=True, parents=True)
    for name, rows in (("historical_spatial_totals", aggregate), ("historical_spatial_per_case", per_case),
                       ("historical_spatial_paired_sign", paired)):
        with (output / (name + ".csv")).open("x", newline="") as stream:
            writer = csv.DictWriter(stream, rows[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    receipt = dict(scope="Development retrospective; cached evaluator rows; no fresh model/vision calls",
                   cohorts=cohorts, source_archive_sha256=SOURCE_SHA, source_csv_sha256=CSV_SHA,
                   submission_sha256=SUPPORT_SHA, protocol_sha256=PROTOCOL_SHA,
                   independent_raw_geometry_matcher_executed_here=False,
                   historical_lab3_transcript_only=True)
    (output / "spatial_provenance.json").write_text(json.dumps(receipt, indent=2) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", required=True, type=Path)
    ap.add_argument("--submission", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path, help="Fresh output directory")
    options = ap.parse_args()
    verify(Path(__file__).with_name("SPATIAL_REPLAY_PROTOCOL.md").read_bytes(), PROTOCOL_SHA)
    if options.out.exists():
        ap.error("Use a new output directory")
    summarize(*read_sources(options.source, options.submission), options.out)


if __name__ == "__main__":
    main()

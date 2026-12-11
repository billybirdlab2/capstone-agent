#!/usr/bin/env python3
"""Offline, one-to-one box scoring for the Lab 4 engine. No model, networking, or third-party packages."""
import argparse
import hashlib
import itertools
import json
import os
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import runner  # shared evidence audit only; geometry matching is independent


def require(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def exact_box(coords):
    require(isinstance(coords, list) and len(coords) == 4 and all(type(v) in (int, float) for v in coords),
            "each box needs four numeric coordinates")
    box = tuple(Fraction(str(v)) for v in coords)
    x0, y0, x1, y1 = box
    require(0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1, "invalid normalized xyxy box")
    return box


def iou(a, b):
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0
    intersection = width * height
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return intersection / (area_a + area_b - intersection)


def minimum_assignment(cost):
    """Rectangular Hungarian algorithm; rows <= columns. Row order and first tied column are stable."""
    if not cost:
        return []
    n, m = len(cost), len(cost[0])
    u, v = [0] * (n + 1), [0] * (m + 1)
    assigned, previous = [0] * (m + 1), [0] * (m + 1)
    for row in range(1, n + 1):
        assigned[0] = row
        slack, visited = [None] * (m + 1), [False] * (m + 1)
        col = 0
        while True:
            visited[col] = True
            source_row = assigned[col]
            delta = None
            next_col = 0
            for j in range(1, m + 1):
                if visited[j]:
                    continue
                reduced = cost[source_row - 1][j - 1] - u[source_row] - v[j]
                if slack[j] is None or reduced < slack[j]:
                    slack[j], previous[j] = reduced, col
                if delta is None or slack[j] < delta:
                    delta, next_col = slack[j], j
            for j in range(m + 1):
                if visited[j]:
                    u[assigned[j]] += delta
                    v[j] -= delta
                elif j:
                    slack[j] -= delta
            col = next_col
            if assigned[col] == 0:
                break
        while col:
            old = previous[col]
            assigned[col] = assigned[old]
            col = old
    return [(assigned[j] - 1, j - 1) for j in range(1, m + 1) if assigned[j]]


def match(predictions, refs, class_aware=False):
    if not predictions or not refs:
        return []
    ps, gs = [sorted(rows, key=lambda r: r["id"]) for rows in (predictions, refs)]
    pb, gb = [list(map(lambda r: exact_box(r["box"]), rows)) for rows in (ps, gs)]
    bonus = min(len(ps), len(gs)) + 1
    overlap = [[iou(a, b) for b in gb] for a in pb]
    # Any extra eligible edge outweighs every possible change in total IoU.
    costs = [[-(bonus + x) if x >= Fraction(1, 2) and
              (not class_aware or ps[i]["category"] == gs[j]["category"] >= 0) else 0
              for j, x in enumerate(row)] for i, row in enumerate(overlap)]
    if len(ps) > len(gs):
        pairs = [(p, g) for g, p in minimum_assignment(list(zip(*costs)))]
    else:
        pairs = minimum_assignment(costs)
    return sorted((ps[p]["id"], gs[g]["id"], overlap[p][g],
                   ps[p]["category"] == gs[g]["category"] >= 0)
                  for p, g in pairs if costs[p][g] < 0)


def fraction(n, d):
    return {"numerator": n, "denominator": d, "value": n / d if d else None}


def score_boxes(preds, references):
    loc = match(preds, references)
    cat = match(preds, references, class_aware=True)
    return {"reviewed": len(references), "mapped_reference": sum(g["category"] >= 0 for g in references),
            "emitted": len(preds), "unmapped_prediction": sum(p["category"] < 0 for p in preds),
            "localized": len(loc), "class_matched": len(cat), "class_agree_geometric": sum(row[3] for row in loc),
            "iou_sum": float(sum(row[2] for row in loc)),
            "localization_pairs": [[p, g, float(x)] for p, g, x, _ in loc],
            "category_pairs": [[p, g, float(x)] for p, g, x, _ in cat]}


def metrics(rows):
    def total(k):
        return sum(r[k] for r in rows)
    return {"cases": len(rows), "empty_output_cases": sum(r["emitted"] == 0 for r in rows),
            "reviewed_object_recall": fraction(total("localized"), total("reviewed")),
            "category_aware_recall": fraction(total("class_matched"), total("reviewed")),
            "category_recall_on_mapped_references": fraction(total("class_matched"), total("mapped_reference")),
            "gold_support_yield": fraction(total("localized"), total("emitted")),
            "class_agreement_on_geometric_matches": fraction(total("class_agree_geometric"), total("localized")),
            "mean_iou_on_geometric_matches": fraction(total("iou_sum"), total("localized"))}


def gold_cases(raw_gold, meta, by_id):
    ref = runner.loads(raw_gold)
    runner.keys(ref, "schema_version data_kind category_map_sha256 cases")
    require(ref["schema_version"] == 1 and ref["data_kind"] == meta["data_kind"] and
            runner.digest(ref["category_map_sha256"]) and isinstance(ref["cases"], list),
            "reference metadata, category map digest or research/fixture scope mismatch")
    result = {}
    for row in ref["cases"]:
        runner.keys(row, "id frame pts_us frame_sha256 reference_source_sha256 objects")
        cid = row["id"]
        require(cid in by_id and cid not in result, "unknown or repeated reference case")
        c = by_id[cid]
        require(c["kind"] == "spatial" and all(row[k] == c[k] for k in ("frame", "pts_us", "frame_sha256")),
                "reference has wrong case kind, source frame, SHA or PTS")
        require(runner.digest(row["reference_source_sha256"]) and isinstance(row["objects"], list),
                "reference source digest/objects missing")
        seen = set()
        for g in row["objects"]:
            runner.keys(g, "id box category")
            require(isinstance(g["id"], str) and g["id"] and g["id"] not in seen, "empty or duplicated Gold object ID")
            seen.add(g["id"])
            require(type(g["category"]) is int and g["category"] >= -1, "invalid category code")
            exact_box(g["box"])
        result[cid] = row
    return ref["category_map_sha256"], result


def check_case(path, lock_path, spatial, gold):
    f, _ = runner.audit(path)
    cid = f["case_id"]
    require(cid in spatial, "only full spatial geometry can be scored; summary-only or unrelated run supplied")
    protocol, lock, base, c = runner.get_inputs(lock_path, cid)
    require(f["protocol_sha256"] == protocol and f["manifest_sha256"] == lock["manifest_sha256"] and
            f["data_kind"] == lock["data_kind"] and all(c[k] == f[k] for k in
            ("kind", "group", "split", "frame", "pts_us", "frame_sha256")), "seal versus frozen protocol identity mismatch")
    inventory = {r: runner.load_artifact(base, c, r) for r in c["routes"]}
    complete = all(inventory.get(r, {}).get("status") == "available" for r in ("native", "sam", "dino"))
    chosen = f["selected_route"]
    if chosen:
        require(chosen in inventory and inventory[chosen]["status"] == "available" and
                inventory[chosen]["source_sha256"] == f["selected_source_sha256"] and
                c["routes"][chosen]["sha256"] == f["selected_artifact_sha256"] and
                inventory[chosen]["predictions"] == f["selected_predictions"],
                "selected geometry or source identity differs from sealed route")
    else:
        require(f["outcome"] == "NEEDS_HUMAN" and f["selected_predictions"] == [], "invalid unselected geometry")
    row = {"case_id": cid, "group": c["group"], "split": c["split"], "mode": f["mode"], "policy": f["policy"],
           "outcome": f["outcome"], "reason": f["stop_reason"], "action_calls": f["tool_calls"],
           "fresh_model_calls": f["model_calls"], "route": chosen, "all_routes_available": complete,
           "reference_available": cid in gold, "primary_eligible": complete and cid in gold,
           "run_seal_sha256": hashlib.sha256((path / "seal.json").read_bytes()).hexdigest()}
    if cid not in gold:
        row["score_status"] = "REFERENCE_UNAVAILABLE"
    elif not chosen and not complete:
        row["score_status"] = "UNSELECTED_INCOMPLETE_SOURCE"
    else:
        row["score_status"] = "SCORED_FULL_INVENTORY" if complete else "SCORED_SELECTION_PARTIAL_INVENTORY"
        row.update(score_boxes(f["selected_predictions"], gold[cid]["objects"]))
    return row


def summarize(rows, spatial):
    groups = {}
    for row in rows:
        key = (row["split"], row["mode"], row["policy"])
        by_case = groups.setdefault(key, {})
        require(row["case_id"] not in by_case, "duplicate case/policy/mode; score repetitions in separate runs")
        by_case[row["case_id"]] = row
    totals = []
    for (split, mode, policy), cases in sorted(groups.items()):
        expected = {cid for cid, c in spatial.items() if c["split"] == split}
        eligible = [r for r in cases.values() if r["primary_eligible"]]
        totals.append({"split": split, "mode": mode, "policy": policy, "planned_spatial_cases": len(expected),
                       "missing_run_ids": sorted(expected.difference(cases)), "observed_run_count": len(cases),
                       "terminal_counts": dict(Counter(r["outcome"] for r in cases.values())),
                       "score_status_counts": dict(Counter(r["score_status"] for r in cases.values())),
                       "all_eligible_attempts": metrics(eligible),
                       "selected_only": metrics([r for r in eligible if r["outcome"] == "SELECTED"])})
    paired = []
    for a, b in itertools.combinations(sorted(groups), 2):
        if a[0] != b[0] or "replay" in (a[1], b[1]):
            continue
        aa, bb = groups[a], groups[b]
        ids = sorted(cid for cid in aa.keys() & bb if aa[cid]["primary_eligible"] and bb[cid]["primary_eligible"])
        differences = []
        for cid in ids:
            left, right = aa[cid], bb[cid]
            differences.append({"case_id": cid, "group": left["group"], "reviewed": left["reviewed"],
                                "localized_delta": right["localized"] - left["localized"],
                                "class_matched_delta": right["class_matched"] - left["class_matched"],
                                "action_calls_delta": right["action_calls"] - left["action_calls"]})
        n = sum(d["reviewed"] for d in differences)
        scenes = {}
        for row in differences:
            scene = scenes.setdefault(row["group"], {"cases": 0, "reviewed": 0, "localized_delta": 0, "class_matched_delta": 0})
            scene["cases"] += 1
            for field in ("reviewed", "localized_delta", "class_matched_delta"):
                scene[field] += row[field]
        paired.append({"split": a[0], "left_mode_policy": a[1:], "right_mode_policy": b[1:], "case_count": len(ids),
                       "right_minus_left_localization": fraction(sum(d["localized_delta"] for d in differences), n),
                       "right_minus_left_category_aware": fraction(sum(d["class_matched_delta"] for d in differences), n),
                       "by_case": differences, "by_scene": scenes})
    return totals, paired


def oracle_rows(case_ids, lock_path, gold):
    rows = []
    for cid in sorted(case_ids):
        _, _, base, case = runner.get_inputs(lock_path, cid)
        candidates = []
        for route in sorted(case["routes"]):
            artifact = runner.load_artifact(base, case, route)
            if artifact["status"] == "available":
                scores = score_boxes(artifact["predictions"], gold[cid]["objects"])
                candidates.append((route, scores))
        if candidates:
            # Stable lexicographic route order breaks equal count ties independently for each metric.
            lr, loc = max(candidates, key=lambda item: item[1]["localized"])
            cr, cat = max(candidates, key=lambda item: item[1]["class_matched"])
            rows.append({"case_id": cid, "split": case["split"], "group": case["group"], "reviewed": loc["reviewed"],
                         "localization_oracle_route": lr, "localization_upper_bound": loc["localized"],
                         "category_oracle_route": cr, "category_upper_bound": cat["class_matched"]})
    return rows


def calculate(args):
    lock_path = args.lock.resolve()
    lock = runner.loads(runner.read(lock_path))
    manifest = (lock_path.parent / lock["manifest"]).resolve()
    raw = runner.read(manifest)
    require(runner.sha(raw) == lock["manifest_sha256"], "frozen manifest changed")
    gold_path = args.gold.resolve()
    require(manifest.parent not in gold_path.parents, "keep Gold outside runtime input directory")
    require(manifest.parent not in args.out.resolve().parents, "keep private score output outside runtime inputs")
    raw_gold = runner.read(gold_path, 256 * 1024 * 1024)
    gold_sha = runner.sha(raw_gold)
    if args.gold_sha256:
        require(args.gold_sha256 == gold_sha, "frozen private reference digest mismatch")
    data = runner.loads(raw)
    by_id = {c["id"]: c for c in data["cases"]}
    category_map, gold = gold_cases(raw_gold, data, by_id)
    spatial = {cid: c for cid, c in by_id.items() if c["kind"] == "spatial"}
    require(spatial, "no full spatial cases in this lock; historical count-only evidence cannot be rematched")
    paths = list(args.run)
    for directory in args.runs:
        require(directory.is_dir(), "--runs needs an existing directory containing spatial run seals")
        paths.extend(sorted(p.parent for p in directory.rglob("seal.json")))
    require(paths, "no sealed runs found")
    rows = [check_case(path, lock_path, spatial, gold) for path in paths]
    totals, paired = summarize(rows, spatial)
    result = {"schema_version": 1, "data_kind": data["data_kind"], "protocol_sha256": runner.sha(runner.read(lock_path)),
              "scorer_sha256": runner.sha(Path(__file__).read_bytes()), "partial_gold": True,
              "gold_sha256": gold_sha, "reference_digest_checked_against_argument": bool(args.gold_sha256),
              "declared_category_map_sha256": category_map, "primary_subset": "All three routes available and reviewed Gold for case.",
              "selected_partial_rows": "Descriptive only; excluded from common-inventory policy comparison.",
              "score_unresolved": "A completed unresolved attempt emits zero predictions on an otherwise eligible case.",
              "missing_runs": "Listed separately and excluded from measured denominators.",
              "denominators": "All reviewed objects for both primary recalls. -1 unmapped cannot form a class-aware match.",
              "pairs": "Inclusive IoU >= 0.5. Maximum cardinality, then maximum total IoU. Each object used once per matching.",
              "case_rows": rows, "policies": totals, "paired_differences": paired,
              "retrospective_gold_oracle": oracle_rows({r["case_id"] for r in rows if r["primary_eligible"]}, lock_path, gold)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    runner.write(args.out, result)
    print("Scored", len(rows), "sealed case-attempt(s); private results:", args.out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lock", type=Path, required=True)
    p.add_argument("--gold", type=Path, required=True, help="private reference manifest outside runtime inputs")
    p.add_argument("--gold-sha256", help="digest recorded before policy outcomes were inspected")
    p.add_argument("--run", type=Path, action="append", default=[], help="one explicit sealed full-spatial run; repeatable")
    p.add_argument("--runs", type=Path, action="append", default=[], help="directory of exclusively full-spatial sealed runs")
    p.add_argument("--out", type=Path, required=True, help="new private score JSON")
    os.umask(0o077)
    try:
        calculate(p.parse_args())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(2, "BLOCKED: " + str(exc) + "\n")


if __name__ == "__main__":
    main()

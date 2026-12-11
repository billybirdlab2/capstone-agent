#!/usr/bin/env python3
"""Recompute paper results from the archived rows and the final public human audit."""
import argparse
import csv
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RELEASE = ROOT / "reviewer_release"
EVIDENCE = RELEASE / "evidence"


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def total(rows, field):
    return sum(int(row[field]) for row in rows)


def count_value(rows, field, value):
    return sum(row[field] == value for row in rows)


def unique_index(rows, field):
    result = {row[field]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate {field} in input")
    return result


def paired(left, right, field):
    if left.keys() != right.keys():
        raise ValueError("Grounding policies were run on different frames")
    wins = ties = losses = 0
    for case, row in left.items():
        difference = int(row[field]) - int(right[case][field])
        wins += difference > 0
        ties += difference == 0
        losses += difference < 0
    return dict(wins=wins, ties=ties, losses=losses)


def grounding(traces):
    stages = {"paired", "extra-paired", "fixed", "extra-fixed"}
    data = [r for r in traces if r["stage"] in stages and r["scope"] == "spatial_summary"]
    policies = {"native": "native", "single_turn": "single", "feedback": "iterative",
                "inspect_both": "fixed2", "conditional": "conditional"}
    frames = {}
    totals = {}
    for name, key in policies.items():
        rows = [r for r in data if r["policy"] == key]
        frames[name] = unique_index(rows, "case")
        totals[name] = {column: total(rows, column) for column in
                        ("reviewed", "loc", "category", "tool_calls", "model_calls")}
    pairs = {}
    for left, right in (("feedback", "native"), ("conditional", "feedback"),
                        ("feedback", "inspect_both")):
        pairs[f"{left}_versus_{right}"] = {
            metric: paired(frames[left], frames[right], metric) for metric in ("loc", "category")}
    return {"frames": len(frames["native"]), "frames_per_scene_group":
            Counter(r["scene"] for r in frames["native"].values()), "by_policy": totals, "paired_frames": pairs}


def repeatability(traces):
    fresh = [row for row in traces if int(row["model_calls"]) > 0]
    repeats = [row for row in fresh if row["stage"] == "reliability"]
    return {"fresh_attempts": len(fresh), "fresh_with_feedback_decision": count_value(fresh, "feedback_observed", "PASS"),
            "repeat_attempts": len(repeats), "repeat_case_counts": Counter(r["case"] for r in repeats),
            "repeat_success_counts": {field: count_value(repeats, field, "PASS")
                                      for field in ("technical_pass", "contract_pass", "feedback_observed", "safe_terminal")}}


def usage_and_outcomes(rows):
    charges = sum(Decimal(r["reported_cost_usd"]) for r in rows if r["reported_cost_usd"])
    elapsed = sum(Decimal(r["elapsed_s"]) for r in rows)
    outcome = Counter()
    for row in rows:
        if row["supported_success"] == "True":
            outcome["SUPPORTED"] += 1
        else:
            if not row["failure_category"]:
                raise ValueError(f"Unexplained unsupported trial {row['slot_id']}")
            outcome[row["failure_category"]] += 1
    return {"trials": len(rows), "distinct_cases": len({r["case_id"] for r in rows}),
            "outcomes": dict(outcome), "inspections": total(rows, "inspections"),
            "attempted_model_calls": total(rows, "model_calls_attempted"),
            "calls_with_reported_cost": total(rows, "cost_records"),
            "known_cost_usd": format(charges, ".7f"),
            "trials_with_reported_token_totals": sum(bool(r["reported_input_tokens"] and
                                                         r["reported_output_tokens"]) for r in rows),
            "reported_input_tokens": sum(int(r["reported_input_tokens"]) for r in rows if r["reported_input_tokens"]),
            "reported_output_tokens": sum(int(r["reported_output_tokens"]) for r in rows if r["reported_output_tokens"]),
            "mean_recorded_elapsed_s": float(round(elapsed / len(rows), 3))}


def architecture():
    directory = EVIDENCE / "overnight"
    trials = read_csv(directory / "TRIAL_RESULTS.csv")
    unique_index(trials, "slot_id")
    grouped = {}
    for cohort in ("real", "synthetic"):
        cohort_rows = [r for r in trials if r["cohort"] == cohort]
        grouped[cohort] = {arm: usage_and_outcomes([r for r in cohort_rows if r["arm"] == arm])
                           for arm in "ABCD"}
    fixed = read_csv(directory / "FIXED_BASELINES.csv")
    unique_index(fixed, "case_id")
    fixed_summary = {c: {"distinct_cases": count_value(fixed, "cohort", c),
                         "supported": sum(r["cohort"] == c and r["supported_success"] == "True" for r in fixed),
                         "supported_abstentions": sum(r["cohort"] == c and r["appropriate_abstention"] == "True"
                                                      and r["supported_success"] == "True" for r in fixed)}
                     for c in ("real", "synthetic")}
    return {"all": usage_and_outcomes(trials), "by_cohort_and_arm": grouped,
            "fixed_once_per_distinct_case": fixed_summary}


def audit():
    reviewed = read_csv(ROOT / "audit/MAST_AUDIT_PUBLIC.csv")
    planned = unique_index(read_csv(EVIDENCE / "audit/MAST_SAMPLE.csv"), "sample_id")
    if unique_index(reviewed, "sample_id").keys() != planned.keys():
        raise ValueError("Final audit differs from the preselected sample")
    for row in reviewed:
        if planned[row["sample_id"]]["case"] != row["case"]:
            raise ValueError("Selected case and reviewed case differ")
    return {"reviewed": len(reviewed), "selection_stages": Counter(r["stage"] for r in planned.values()),
            "distinct_cases": len({r["case"] for r in reviewed}), "dispositions": Counter(r["review_status"] for r in reviewed),
            "failure_case_counts": Counter(r["case"] for r in reviewed if r["review_status"] == "FAILURE"),
            "failure_codes": Counter(r["mast_code"] for r in reviewed if r["review_status"] == "FAILURE")}


def recompute():
    trace_index = read_csv(EVIDENCE / "audit/TRACE_INDEX.csv")
    tracking = read_csv(EVIDENCE / "rich/RICH_PER_CASE.csv")
    challenge = json.loads((RELEASE / "extensions/CHALLENGE_BASELINE_RESULTS.json").read_text())
    challenge_rows = challenge["baseline_results"] + challenge["adaptive_results"]
    tracking_summary = {}
    for policy in ("fixed", "single", "iterative"):
        rows = [r for r in tracking if r["policy"] == policy]
        tracking_summary[policy] = {"planned": len(rows), "completed": count_value(rows, "status", "COMPLETE"),
                                    "unrun": count_value(rows, "status", "NOT_RUN"),
                                    "supported": count_value(rows, "reviewed_endpoint", "True"),
                                    "model_calls": total(rows, "fresh_model_calls")}
    return {"grounding": grounding(trace_index), "initial_tracking": tracking_summary,
            "architecture": architecture(), "repeatability": repeatability(trace_index), "human_audit": audit(),
            "separate_designed_challenge": {policy: {
                "tested": count_value(challenge_rows, "policy", policy),
                "supported": sum(r["supported"] for r in challenge_rows if r["policy"] == policy)}
                for policy in sorted({r["policy"] for r in challenge_rows})}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print newly calculated JSON instead of checking the saved result")
    args = parser.parse_args()
    calculated = recompute()
    if args.json:
        print(json.dumps(calculated, sort_keys=True, indent=2))
        return
    saved = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    if calculated != saved:
        raise SystemExit("Stored analysis differs; inspect 'python3 analysis/recompute.py --json' to locate the change.")
    print("Paper results verified: matched grounding, tracking, architecture, repeatability, audit and designed controls.")


if __name__ == "__main__":
    main()

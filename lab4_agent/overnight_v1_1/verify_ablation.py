#!/usr/bin/env python3
"""Offline independent replay for a single frozen slot or fixed baseline."""
import argparse
import json
import sys
from pathlib import Path

import campaign
import plan
from policy import verify_trial
from reporting import ledger_binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path, help="Existing overnight campaign directory")
    parser.add_argument("--slot", required=True, help="A schedule slot such as T0001, or a baseline such as F-R01")
    args = parser.parse_args()
    root = args.run_dir.expanduser().resolve()
    with campaign.locked(root):
        protocol, rows, cases = plan.load(root)
        schedule = {s["slot_id"]: s for s in rows}
        schedule.update({s["slot_id"]: s for s in (campaign.baseline_slot(c) for c in cases.values())})
        if args.slot not in schedule:
            raise ValueError("Unknown frozen slot")
        slot = schedule[args.slot]
        case = cases[slot["case_id"]]
        fixed = slot["arm"] == "F"
        trial = campaign.baseline_dir(root, case) if fixed else root / "trials" / args.slot
        phase = "fixed" if fixed else protocol["mode"]
        result, events = verify_trial(trial, slot, case, plan.case_data(root, case), plan.dr_for(root),
                                      campaign.digest_protocol(root), mode=phase)
        ledger_binding(events, [e for e in campaign.read_ledger(root) if e["slot_id"] == args.slot])
        print(json.dumps({"verified": True, "slot_id": args.slot, "mode": phase,
                          "case_id": case["id"], "arm": slot["arm"], "authority": result["authority"],
                          "final_disposition": result["final_disposition"], "diagnosis": result["diagnosis"],
                          "failure_category": result["failure_category"], "evidence_digest": result["evidence_digest"],
                          "inspections": result["inspections"], "model_calls": result["attempted_model_calls"]},
                         sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError) as exc:
        print("Replay blocked:", str(exc), file=sys.stderr)
        sys.exit(1)

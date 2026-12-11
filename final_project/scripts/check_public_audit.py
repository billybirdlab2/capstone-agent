"""Join all completed review rows to the predeclared sample and check the public summary."""
import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "reviewer_release"


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    public = ROOT / "audit/MAST_AUDIT_PUBLIC.csv"
    audit = rows(public)
    require(public.read_bytes() == (REVIEW / "ui/reviewed.csv").read_bytes(), "Viewer audit differs")
    frozen = rows(REVIEW / "evidence/audit/MAST_SAMPLE.csv")
    ids = [(r["sample_id"], r["case"]) for r in audit]
    require(len(ids) == len(set(ids)) == 20, "Missing or duplicate review")
    require(ids == [(r["sample_id"], r["case"]) for r in frozen], "Review identities differ from the frozen sample")
    require(all(r["predeclared_status"] == "BEFORE_STAGE" for r in frozen), "Unfrozen sample")
    require(not any("reviewer" in k.lower() or "note" in k.lower() for k in audit[0]), "Private review field")
    for row in audit:
        require(bool(row["proposed_fix"]) == (row["review_status"] == "FAILURE"), "Failure protection is missing or misassigned")
        excerpt = json.loads((REVIEW / f"evidence/audit/excerpts/{row['sample_id']}.json").read_text())
        require(excerpt["case"] == row["case"], f"Case differs for {row['sample_id']}")
        terminal_step = excerpt["events"][-1]["seq"]
        require(row["step_reference"] == f"event {terminal_step}; archived score row", "Step reference differs")
    status = Counter(r["review_status"] for r in audit)
    code = Counter(r["mast_code"] for r in audit if r["review_status"] == "FAILURE")
    summary = json.loads((ROOT / "audit/MAST_AUDIT_PUBLIC_SUMMARY.json").read_text())
    expected = {
        "sampled_attempts": len(audit),
        "conclusive_attempts": len(audit) - status["UNVERIFIED"],
        "confirmed_failure_attempts": status["FAILURE"],
        "no_specific_audited_failure_observed": status["NO_OBSERVED_FAILURE"],
        "inconclusive_attempts": status["UNVERIFIED"],
        "mast_3_2_incomplete_verification": code["3.2"],
        "mast_1_1_provisional_interface_failure": code["1.1"],
        "distinct_grounding_scene_for_four_repeats": len({r["case"] for r in audit if r["mast_code"] == "3.2"}),
    }
    require(all(summary[k] == v for k, v in expected.items()), "Review summary differs from reviewed records")
    require(status == {"FAILURE": 5, "NO_OBSERVED_FAILURE": 12, "UNVERIFIED": 3}, "Disposition mismatch")
    require(code == {"3.2": 4, "1.1": 1}, "Failure coding mismatch")
    print("Human audit: 20 records matched to their frozen cases and final steps; "
          "5 failures, 12 without a specific audited failure, 3 inconclusive.")


if __name__ == "__main__":
    main()

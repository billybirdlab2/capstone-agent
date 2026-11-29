"""Read-only diagnostic for the genuine v1.11 Q1 receipts shipped in the v1.12 release."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

RELEASE_SHA = "7004af816b8a0bf3fd93f1151bf6b5b4c9e45928397fd316bed4e342b57df1f6"
ROOT = "N25_Repaired_Full_Run_v1_12/"
PREFIX = "evidence/v112_q1_failure/"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect(path):
    if digest(Path(path).read_bytes()) != RELEASE_SHA:
        raise ValueError("This diagnostic is pinned to the archived v1.12 distribution.")
    with ZipFile(path) as archive:
        manifest = dict(line.split("  ", 1)[::-1] for line in archive.read(ROOT + "MANIFEST.sha256").decode().splitlines())

        def member(name):
            data = archive.read(ROOT + PREFIX + name)
            if digest(data) != manifest[PREFIX + name]:
                raise ValueError("Release member digest mismatch")
            return json.loads(data), digest(data)

        gate, gate_sha = member("Q1.json")
        if gate.get("test_fixture") is not False or gate.get("gold_used") is not False:
            raise ValueError("Unrecognized qualification provenance")
        progress, progress_sha = member("Q1_PROGRESS.json")
        probes = []
        for measurement in progress["measured"]:
            mode = measurement["mode"]
            if mode not in {"remove", "restart"}:
                raise ValueError("Unexpected probe mode")
            capacity, cycle = int(measurement["capacity"]), int(measurement["cycle"])
            probe, source = member(f"{mode}_{capacity:02}_{cycle}_result.json")
            if (source != measurement["sha256"] or probe["mode"] != mode or probe["capacity"] != capacity
                    or probe["status"] != measurement["status"] or probe["gold_used"] is not False):
                raise ValueError("Probe does not agree with qualification progress")
            probes.append(dict(mode=mode, capacity=capacity, status=probe["status"], source_sha256=source))
            if mode == "restart":
                state = probe
                restart_sha = source
        steps = state["steps"]
        rows = []
        for s in steps:
            if any(a["requested_frame"] > a["allowed_current_frame"] for a in s["accesses"]):
                raise ValueError("The qualification probe requested a future frame")
            rows.append({"probe_index":s["index"], "source_frame_index":s["source_frame_index"],
                         "pts_s":state["timestamps"][s["index"]],"visible_ids_reported":len(s["visible_ids"]),
                         "seed_ids_reported":len(s["seed_ids"])})
        return {"schema_version":1,"observation":"retrospective N25 qualification diagnostic",
                "source_execution_release":"v1.11","distribution":"v1.12","release_archive_sha256":RELEASE_SHA,
                "gate":"Q1","gate_status":gate["status"],"finished_utc":gate["finished_utc"],
                "native_removal_qualified":gate["native_removal_qualified"],"fallback_qualified":gate["fallback_qualified"],
                "probes":probes,"restart_reason":state["reason"],"restart_steps":rows,
                "gate_receipt_sha256":gate_sha,"progress_receipt_sha256":progress_sha,
                "restart_receipt_sha256":restart_sha,"evidence_scope":"Original probe-reported counts. Individual mask bytes and boundary IoUs were not independently available. Current v1.12 status and cohort coverage require separate receipts."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.archive), indent=2))

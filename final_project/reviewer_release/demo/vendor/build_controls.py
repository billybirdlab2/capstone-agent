"""Artificial counterfactuals. Runtime data and an independently declared offline oracle."""

import hashlib
import json
import random

SEED = 29520261129
LANE_TOOLS = ["inspect_continuity_A", "inspect_continuity_B"]
GATE_TOOLS = ["inspect_restart", "inspect_removal"]

# These experimental manipulations are data, independent of either policy or verifier.
SAVED = [(1, 0), (0, 1), (1, 1), (0, 0)]
TECHNICAL = [((1, 1), (1, 1)), ((1, 0), (1, 0)), ((0, 0), (0, 0)), ((1, 1), (1, 0))]
GATES = [("PASS", "BLOCKED", "boundary_reproduction"), ("FAIL", "PASS", "unreported"),
         ("PASS", "FAIL", "other"), ("FAIL", "FAIL", "other")]

# Frozen expected outcomes, never passed to the planner or used to make its decisions.
ORACLE = ("route_A_only", "route_B_only", "both_routes", "neither_route",
          "registration_and_visibility", "registration_only", "neither_property", "mixed_routes",
          "restart_boundary", "removal_failure", "other_restart_failure", "needs_human")


def canon(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(value).hexdigest()


def provenance(case_id, member, content):
    return digest(canon(["ME295_ARTIFICIAL_CONTROL_V1", case_id, member, content]))


def window(case_id, kind, states):
    lanes = {"A": [], "B": []}
    for i in range(3):
        refresh = i == 0 or (kind == "technical_window" and i == 2)
        counts = [(1, 1) if refresh else values for values in states]
        frame = provenance(case_id, "synthetic_frame", [i, counts])
        for lane, (active, visible) in zip(lanes, counts):
            row = dict(index=i, native_index=i, pts_s=101.0+i, frame_sha256=frame,
                       refresh=refresh, saved=True, visible=visible)
            if kind == "technical_window":
                row["active"] = active
            lanes[lane].append(row)
    return dict(kind=kind, lanes=lanes, source_hashes=[provenance(case_id, lane, rows)
                                                      for lane, rows in lanes.items()])


def qualification(case_id, removal, restart, reason):
    gate = "BLOCKED" if "BLOCKED" in (removal, restart) else "FAIL"
    probes = []
    for mode, status in (("remove", removal), ("restart", restart)):
        row = dict(mode=mode, capacity=4, status=status)
        probes.append(dict(row, source_sha256=provenance(case_id, "synthetic_probe", row)))
    steps = [dict(probe_index=i, source_frame_index=i, pts_s=101.0+i,
                  visible_ids_reported=1, seed_ids_reported=int(i == 0)) for i in range(3)]
    return dict(kind="qualification", gate=gate, native_removal_qualified=removal == "PASS",
                fallback_qualified=restart == "PASS", probes=probes, restart_reason=reason,
                restart_steps=steps, source_gate=provenance(case_id, "gate", [gate, removal, restart]),
                source_progress=provenance(case_id, "progress", [probes, steps, reason]))


def fixture(ordinal, case_id):
    if not 1 <= ordinal <= 12:
        raise ValueError("Artificial fixture ordinal must be between 1 and 12")
    if ordinal <= 4:
        return window(case_id, "saved_window", [(1, int(v)) for v in SAVED[ordinal-1]])
    if ordinal <= 8:
        return window(case_id, "technical_window", TECHNICAL[ordinal-5])
    return qualification(case_id, *GATES[ordinal-9])


def synthetic_cases(seed=SEED):
    """Return (public case metadata, approved generated data, offline reference) triples."""
    display = ["S%02d" % i for i in range(1, 13)]
    random.Random("ME295-display-v1/%s" % seed).shuffle(display)
    result = []
    for ordinal, cid in enumerate(display, start=1):
        data = fixture(ordinal, cid)
        sha = digest(canon(data) + b"\n")
        case = dict(id=cid, group="synthetic_" + data["kind"], kind=data["kind"],
                    revision="artificial_v1", split="synthetic", artifact_sha256=sha)
        required = GATE_TOOLS if data["kind"] == "qualification" else LANE_TOOLS
        ref = dict(case_id=cid, acceptable_answers=[ORACLE[ordinal-1]], required_tools=list(required),
                   artifact_sha256=sha, reference_status="DECLARED_SYNTHETIC", fixture_id="S%02d" % ordinal,
                   abstention_rule="Requires both returned inspections; dual failure is intentionally unresolved.")
        result.append((case, data, ref))
    return sorted(result, key=lambda triple: triple[0]["id"])

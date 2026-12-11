"""Version 1 field contracts for the replay formats present in the frozen evidence."""
from collections import defaultdict

EVENT_SHAPES = {
    "initial": ["event seq observation", "event seq digest observation",
                "event seq route artifact_sha256 receipt_sha256 execution numeric_observation",
                "event seq route artifact_sha256 receipt_sha256 source_sha256 observation"],
    "decision": ["event seq authority decision digest receipt valid", "event seq authority decision failure_category index valid",
                 "event seq decision live_model_attempt receipt_sha256 reported_model valid",
                 "event seq decision model model_decision packet receipt_sha256 valid"],
    "tool": ["event seq action route artifact_sha256 receipt_sha256 execution numeric_observation",
             "event seq action route artifact_sha256 receipt_sha256 source_sha256 observation"],
    "model_request": ["event seq digest packet_sha256 choice_count",
                      "event seq case choices initial observations packet_sha256 remaining_inspections remaining_model_decisions"],
    "inspection_request": ["event seq tool", "event seq digest tool"],
    "feedback": ["event seq observation observation_sha256 tool", "event seq observation observation_sha256 tool digest elapsed_s"],
}
CASE_FIELDS="case_id title question cohort scope initial_observation available_inspection_ids artifact_digests source_version data_policy_status"
TRACE_FIELDS="id original_id case_id policy model original_mode display_mode protocol_sha256 source locator source_file_sha256 source_trace_sha256 projection_sha256 events final evaluation verification_scope"


def fields_ok(obj, declared):
    return isinstance(obj, dict) and set(obj) == set(declared.split())


def valid_event(obj):
    return (isinstance(obj, dict) and type(obj.get("seq")) is int and obj["seq"] >= 0 and
            any(fields_ok(obj,s) for s in EVENT_SHAPES.get(obj.get("event"), [])))


def catalog(data, traces, primary, runtimes):
    source_version="Frozen Lab 4 evidence and pinned course kits"
    policy_status="Numeric course-review projection. Owner approval required for public release."
    out={}
    for f in data:
        cid=f["id"]
        from rich_common import REGISTRY
        import diagnostic_runner
        _, raw = runtimes[cid]
        out[cid]=dict(case_id=cid,title=f["title"],question=REGISTRY[f["kind"]]["question"],cohort=f["cohort"],
                      scope=f["kind"],initial_observation=diagnostic_runner.initial(raw),
                      available_inspection_ids=REGISTRY[f["kind"]]["tools"],artifact_digests=[f["source_sha256"]],
                      source_version=source_version,data_policy_status=policy_status)
    by_case=defaultdict(list)
    for tr in traces.values():
        by_case[tr["case_id"]].append(tr)
    for cid in sorted({r['case'] for r in primary}):
        first=by_case[cid][0]["events"][0] if by_case[cid] else {}
        scope="qualification" if cid=="C09" else "spatial_summary"
        question=("Did the selected component qualify the tracker?" if cid=="C09" else "Which saved object locations should be used for this frame?")
        out[cid]=dict(case_id=cid,title=cid + " · " + ("Tracker qualification" if cid=="C09" else "Object localization"),
                      question=question,cohort="archived_research",scope=scope,
                      initial_observation=first.get("numeric_observation",first.get("observation")),
                      available_inspection_ids=["remove","restart"] if cid=="C09" else ["sam","dino"],
                      artifact_digests=sorted({e["artifact_sha256"] for t in by_case[cid] for e in t["events"] if "artifact_sha256" in e}),
                      source_version=source_version,data_policy_status=policy_status)
    return out

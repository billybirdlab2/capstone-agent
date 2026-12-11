"""Build the reviewer projection from pinned, allowlisted numerical exports."""
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "vendor"))
import build_controls
import diagnostic_runner as diagnostic
import policy
from protocol import loads
from schemas import catalog

TABLES = {
    "primary": "primary/results_by_case.csv", "primarySummary": "primary/results_by_policy.csv",
    "index": "audit/TRACE_INDEX.csv", "trajectory": "audit/TRAJECTORY_CHECKS.csv",
    "rich": "rich/RICH_PER_CASE.csv", "trials": "overnight/TRIAL_RESULTS.csv",
    "baselines": "overnight/FIXED_BASELINES.csv", "arms": "overnight/POLICY_SUMMARY.csv",
    "intervals": "audit/RELIABILITY_INTERVALS.csv", "allFive": "audit/PASS_ALL_FIVE.csv",
    "sample": "audit/MAST_SAMPLE.csv", "audit": "audit/MAST_AUDIT.csv",
    "behavioral": "behavioral/BEHAVIORAL_RESULTS.csv", "repeats": "primary/reliability_trials.csv",
    "behavioralFresh": "behavioral/BEHAVIORAL_FRESH.csv", "behavioralPairs": "behavioral/BEHAVIORAL_PAIRS.csv",
}
GROUNDING = ("native", "single", "iterative", "fixed2", "conditional")
STAGES = ("fixed", "paired", "extra-fixed", "extra-paired")
QUESTIONS = {"R01": "Which component blocked tracker qualification?", "R02": "Did registered objects keep visible locations between updates?",
             "R03": "Did either tracker retain visible masks between updates in the first saved window?",
             "R04": "Did either tracker retain visible masks between updates in the second saved window?",
             "R05": "Did either tracker retain visible masks between updates in the third saved window?"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()


def unique(rows, **criteria):
    matches = [r for r in rows if all(r[k] == v for k, v in criteria.items())]
    check(len(matches) == 1, f"Expected one result for {criteria}, found {len(matches)}")
    return matches[0]


def read_sources(root):
    pins = loads((HERE / "fixtures/evidence_pins.json").read_bytes())
    raw = {}
    for name, digest in pins.items():
        p = root / name
        check(p.resolve().is_relative_to(root.resolve()) and not p.is_symlink(), "Invalid source location")
        content = p.read_bytes()
        check(sha(content) == digest, "Source digest mismatch: " + name)
        raw[name] = content
    return raw, pins


def project_trace(key, case_id, policy_id, events, final, evaluation, source, locator, pins, mode, protocol, original=None):
    original_model = next((r.get("reported_model") or r.get("model") or (r.get("receipt") or {}).get("model")
                           for r in events if r.get("reported_model") or r.get("model") or (r.get("receipt") or {}).get("model")), None)
    return dict(id=key, original_id=locator, case_id=case_id, policy=policy_id, model=original_model,
                original_mode=mode, display_mode="recorded", protocol_sha256=protocol, source=source,
                locator=locator, source_file_sha256=pins[source], source_trace_sha256=original,
                projection_sha256=sha(json_bytes([events, final, evaluation])), events=events, final=final,
                evaluation=evaluation, verification_scope="Exported events, archive checksums and endpoint table join. Original ledger bytes and provider envelopes are outside this export.")


def make_traces(raw, pins, tables):
    traces = {}
    primary = tables["primary"]
    rows = tables["index"]
    for key, source, stage in [
        ("C03/iterative", "primary/traces/smoke_C03_iterative.json", "smoke"),
        ("C03/conditional", "primary/traces/fixed_C03_conditional.json", "fixed"),
        ("C09/iterative", "primary/traces/diagnose_C09_iterative.json", "diagnose")]:
        entry = loads(raw[source])
        final = entry["final"]
        lookup = dict(case=final["case_id"], stage=stage, policy=final["policy"])
        row = unique(primary, **lookup)
        index = unique(rows, **lookup)
        traces[key] = project_trace(key, final["case_id"], final["policy"], entry["steps"], final, row, source,
                                    "/".join([stage, row["trial"], row["case"], row["policy"]]), pins,
                                    final["mode"], final["protocol_sha256"], index["source_trace_sha256"])
    for sample in tables["sample"]:
        key = sample["sample_id"]
        source = "audit/excerpts/" + key + ".json"
        entry = loads(raw[source])
        lookup = {k:sample[k] for k in ("stage", "trial", "case", "policy")}
        row = unique(primary, **lookup)
        traces[key] = project_trace(key, entry["case"], entry["policy"], entry["events"], entry["terminal"], row,
                                    source, key, pins, "fresh", entry["protocol_sha256"], entry["source_trace_sha256"])
    traces["C01/iterative"] = dict(traces["S001"], id="C01/iterative")
    source = "rich/RICH_TRACE_EXCERPTS.json"
    rich = loads(raw[source])
    for name, entry in rich["excerpts"].items():
        c, p = entry["case_id"], entry["policy"]
        key = c + "/" + p
        row = unique(tables["rich"], case_id=c, policy=p)
        traces[key] = project_trace(key, c, p, entry["steps"], entry["final"], row, source,
                                    "excerpts." + name, pins, entry["final"]["mode"], rich["protocol_sha256"])
    source = "overnight/TRACE_EXAMPLES.json"
    receipt = loads(raw["overnight/VERIFICATION.json"])
    for name, entry in loads(raw[source]).items():
        key = entry["slot_id"]
        row = unique(tables["trials"], slot_id=key)
        final = {k:v for k,v in entry.items() if k != "steps"}
        traces[key] = project_trace(key, entry["case_id"], entry["arm"], entry["steps"], final, row, source,
                                    name, pins, entry["mode"], receipt["protocol_sha256"])
    return traces


def summarize_grounding(rows):
    summaries = []
    for p in GROUNDING:
        group = [r for r in rows if r["scope"] == "spatial_summary" and r["stage"] in STAGES and r["policy"] == p]
        check(len(group) == len({r["case"] for r in group}) == 14, "Grounding cohort changed")
        counts = {k:sum(int(r[k]) for r in group) for k in ("reviewed", "loc", "category", "tool_calls", "model_calls")}
        summaries.append(dict(policy=p, cases=len(group), **counts))
    return summaries


def runtime_cases():
    cases = {c["id"]:(c, data) for c, data, _ in build_controls.synthetic_cases()}
    for p in (HERE / "fixtures/tracking").glob("R??.json"):
        data = loads(p.read_bytes())
        cases[p.stem] = ({"id":p.stem, "kind":data["kind"]}, data)
    return cases


def from_runtime(cid, title, cohort, data, expected, source_digest):
    tools = list(policy.required_tools(data["kind"]))
    observations = {tool:diagnostic.dispatch(data, tool) for tool in tools}
    return dict(id=cid, title=title, kind=data["kind"], cohort=cohort, observations=observations, expected=expected,
                required_tools=tools, source_sha256=source_digest)


def fixtures(traces, rich_rows, baseline_rows):
    result = []
    for case, data, ref in build_controls.synthetic_cases():
        cid = case["id"]
        result.append(from_runtime(cid, {"qualification":"Qualification checks", "saved_window":"Masks between updates",
                            "technical_window":"Registration and visibility"}[case["kind"]] + " · " + cid,
                            "designed_control", data, ref["acceptable_answers"][0], case["artifact_sha256"]))
    for cid in QUESTIONS:
        content = (HERE / "fixtures" / "tracking" / (cid + ".json")).read_bytes()
        row = unique(rich_rows, case_id=cid, policy="fixed")
        check(sha(content) == row["source_sha256"], "Historic fixture digest mismatch: " + cid)
        result.append(from_runtime(cid, QUESTIONS[cid], "technical_probe" if cid == "R02" else "archived_research",
                                   loads(content), row["decision"], row["source_sha256"]))
    for fixture in result:
        key = fixture["id"]
        row = unique(baseline_rows, case_id=key)
        ids = {tool:policy.digest(ob) for tool, ob in fixture["observations"].items()}
        check(policy.digest(ids) == row["evidence_digest"], "Original fixed evidence differs: " + key)
    return result


def project(root):
    raw, pins = read_sources(root)
    tables = {k:list(csv.DictReader(io.StringIO(raw[v].decode()))) for k,v in TABLES.items()}
    traces = make_traces(raw, pins, tables)
    fs = fixtures(traces, tables["rich"], tables["baselines"])
    return dict(schema_version=1, sources=pins, tableSources=TABLES, tables=tables, traces=traces, fixtures=fs,
                cases=catalog(fs,traces,tables["primary"],runtime_cases()), grounding=summarize_grounding(tables["primary"]), failedTurns=loads(raw["primary/FAILED_MODEL_TURNS.json"]),
                originalVerification=loads(raw["overnight/VERIFICATION.json"]))


if __name__ == "__main__":
    print(json_bytes(project(HERE.parent / "evidence")).decode())

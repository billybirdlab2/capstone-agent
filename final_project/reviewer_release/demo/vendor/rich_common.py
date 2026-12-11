"""Pinned archive readers, typed registry and local file operations for rich diagnostics."""
import csv
import importlib.util
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from protocol import canon, exact, exclusive as install_exclusive, file_sha as hfile, load as readj, loads as strict_load, require, sha

MODEL = "claude-opus-5-5"
KIT_DIGESTS = {
    "n25_probe.py": "29fe93b73e08bf1641feda7d7e7f0b4db5a6a4da339ef4b968ba43886be065b2",
    "historical/summarize_n25_v18.py": "3cc28e4a43ba46c4195e7e09b53cf7451e975a39a74b5c059db389bedc23c236",
    "engine/runner.py": "8e95c06ea29a786b562107657d2eff72be89f9c19d2056dd4c839d9a0eda9360",
    "engine/claude_adapter.py": "1a297b7557bf075d2ba5b48b461a970123c8a69e7729d202d8aceb9be41f0dd0",
}
REGISTRY = {
    "qualification": {
        "question": "Which recorded component explains this historical gate outcome? Distinguish component evidence from overall qualification.",
        "tools": ["inspect_restart", "inspect_removal", "inspect_probe_steps"],
        "hypotheses": {"restart_boundary": "inspect_restart", "removal_failure": "inspect_removal",
                       "other_restart_failure": "inspect_restart"},
    },
    "saved_window": {
        "question": "Across the two routes in this three-frame window, which share evidence of visible masks on saved non-refresh frames?",
        "tools": ["inspect_continuity_A", "inspect_continuity_B"],
        "hypotheses": {x: "both" for x in ["both_routes", "route_A_only", "route_B_only", "neither_route"]},
    },
}
REGISTRY["technical_window"] = dict(REGISTRY["saved_window"],
    question="On the off-initialization frame of a three-frame native API probe, which properties persisted on both routes: active registrations, visible masks, both or neither? Choose mixed_routes if the routes disagree.",
    hypotheses={x:"both" for x in ("registration_and_visibility","registration_only","visibility_only","neither_property","mixed_routes")})
POLICIES = ("fixed", "single", "iterative")
RELEASE_DIGEST = "7004af816b8a0bf3fd93f1151bf6b5b4c9e45928397fd316bed4e342b57df1f6"
V18_DIGEST = "73f7e0bce9b7cc99f0fa0ddeb3f3fd295589162ac654846d35a103fd10a246f3"

def digest(x):
    return isinstance(x, str) and bool(re.fullmatch(r"[0-9a-f]{64}", x))

def exclusive(path, raw):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    install_exclusive(path,raw)

def writej(path, obj):
    exclusive(path, canon(obj) + b"\n")

def csvout(path, fields, rows):
    import io
    s = io.StringIO()
    w = csv.DictWriter(s, fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    exclusive(path, s.getvalue().encode())

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def fresh_dir(path):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False, mode=0o700)
    return path

def load_kit(kit, member):
    path = Path(kit) / member
    require(hfile(path) == KIT_DIGESTS[member], "Wrong v1.2 kit member: " + member)
    spec = importlib.util.spec_from_file_location("qualified_" + path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def code_digests():
    here = Path(__file__).resolve().parent
    return {name: hfile(here / name) for name in ("protocol.py", "rich_common.py", "case_builder.py",
            "diagnostic_runner.py", "score_diagnostics.py")}

def schema(obj, names):
    exact(obj,names)

def nat(i):
    return type(i) is int and i >= 0

def scalar(x):
    return type(x) in (float, int) and math.isfinite(x) and x >= 0

def read_case_data(work, c):
    cid = c["id"]
    require(isinstance(cid, str) and re.fullmatch(r"R[0-9]{2}", cid), "Unrecognized case ID")
    root = Path(work).resolve() / "runtime"
    p = root / "artifacts" / (cid + ".json")
    require(p.resolve() == p and hfile(p) == c["artifact_sha256"], "Case artifact moved or changed")
    data = readj(p)
    require(c["kind"] in REGISTRY and c["kind"] == data["kind"], "Invalid registry kind")
    validate_data(data)
    return data

def validate_data(a):
    if a["kind"] == "qualification":
        schema(a, "kind gate native_removal_qualified fallback_qualified source_gate source_progress probes restart_reason restart_steps")
        require(a["gate"] in {"PASS","FAIL","BLOCKED"} and all(type(a[k]) is bool for k in
                ("native_removal_qualified","fallback_qualified")), "Unknown gate")
        require(all(digest(a[k]) for k in ("source_gate", "source_progress")), "Invalid digest")
        for p in a["probes"]:
            schema(p, "mode capacity status source_sha256")
            require(p["mode"] in ("remove", "restart") and nat(p["capacity"]) and
                    p["status"] in ("PASS", "BLOCKED", "FAIL") and digest(p["source_sha256"]), "Invalid probe")
        require(any(p["mode"]=="restart" for p in a["probes"]), "Missing restart")
        require(a["restart_reason"] in ("boundary_reproduction", "other", "unreported"), "Unknown reason")
        for s in a["restart_steps"]:
            schema(s, "probe_index source_frame_index pts_s visible_ids_reported seed_ids_reported")
            require(all(nat(s[k]) for k in s if k != "pts_s") and scalar(s["pts_s"]), "Invalid probe step")
    else:
        schema(a, "kind lanes source_hashes")
        require(a["kind"] in ("saved_window","technical_window") and set(a["lanes"]) == {"A","B"}, "Unknown temporal scope")
        require(a["source_hashes"] and all(digest(v) for v in a["source_hashes"]), "Invalid sources")
        identities = []
        for rows in a["lanes"].values():
            require(len(rows) == 3, "Expected a three-frame source window")
            for row in rows:
                schema(row, "index native_index pts_s frame_sha256 refresh saved visible" + (" active" if a["kind"]=="technical_window" else ""))
                if a["kind"]=="technical_window":
                    require(nat(row["active"]), "Invalid registration count")
                require(nat(row["index"]) and nat(row["native_index"]) and scalar(row["pts_s"]) and
                        digest(row["frame_sha256"]) and type(row["refresh"]) is bool and row["saved"] is True
                        and nat(row["visible"]), "Invalid source-frame binding")
            require([x["index"] for x in rows] == list(range(rows[0]["index"],rows[0]["index"]+3))
                    and all(rows[i]["pts_s"] < rows[i+1]["pts_s"] for i in range(2))
                    and [x["refresh"] for x in rows] == ([True,False,True] if a["kind"]=="technical_window" else [True,False,False]), "Invalid causal window")
            identities.append([tuple(x[k] for k in ("index","native_index","pts_s","frame_sha256","refresh")) for x in rows])
        require(identities[0] == identities[1], "Lane frame identities differ")

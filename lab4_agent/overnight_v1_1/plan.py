"""Immutable plan and input bindings for the supplemental study (Python >= 3.9)."""
import csv
import importlib
import io
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile

from build_controls import SEED, canon, digest, fixture, ORACLE, GATE_TOOLS, LANE_TOOLS, synthetic_cases

MODEL = "claude-opus-5-5"
HISTORICAL_LOCK = "6acb4beaa3a2a230f89f29b6139e3064b6e6042c003680e25f80a570487ed430"
HISTORICAL_REFERENCE = "4ac57955b32b5dd83f20f4c451705ac61fd064fb4825e1f59b8c60a69bb58e35"
HISTORICAL_PROMPT = "e0da90637fcc80594273a49f9bf4a62cda7b60189b9c15d956fdcfc1fdb77593"
V12 = "ME295_Lab4_Execution_Kit_v1_2"
# The owner's combined RETURN_STATUS independently commits the top-level release manifest.
RELEASE = {"SHA256SUMS.txt":"7378402712b1ef072d7b315f59c60bd23a9a704a2273a8b2b806bc25b12ea840",
           "lab4.py":"db46607b62e14e877cbe79503839ed32a6465977b622002c2238b863ab91f866",
           "extension/SHA256SUMS.txt":"93bd64a42c767934286afcb00565c536dd33c37f39ec72f60a810f9e271993d3",
           V12+"/SHA256SUMS.txt":"660f8210a850463beb473d5b9c24bd364373639bacc202e5f48ad66b3758f657"}
ENGINE = {"engine/claude_adapter.py": "1a297b7557bf075d2ba5b48b461a970123c8a69e7729d202d8aceb9be41f0dd0",
          "engine/runner.py": "8e95c06ea29a786b562107657d2eff72be89f9c19d2056dd4c839d9a0eda9360"}
EXTENSION = {"protocol.py":"45ec06127539e4fe046505ddf3c9211a0dfd5fd48b0b62b1547bb89022f50b9b",
             "rich_common.py":"591d65bfc7fec0f9745f02dc54d83c2e3b70986e20671de883ca8e7e8fa875d5",
             "diagnostic_runner.py":"dceb808e874bb0454bc024a9a6c5309398c001ea89e62d139fd2027829024194",
             "case_builder.py":"055285ea6d5632a2ca36009bf54fc128aa0d4689c861984139603e082ce1e32d",
             "score_diagnostics.py":"63faaebfa5f6937c30f49a962ad11990096886b40ad8817ab895503b88a195ae"}
ARMS = {"A":3, "B":3, "C":2, "D":2}
PROFILES = {"full": (6, True, 422), "reduced": (3, True, 272), "core": (6, False, 302)}
FIELDS = ["slot_id","cohort","case_id","group","repeat","block","arm","planned_order","max_calls"]
CODE_ROOT = Path(__file__).resolve().parent
CODE_LIMIT = 2 * 1024 * 1024


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def child(root, relative):
    root = Path(root).resolve()
    p = Path(relative)
    require(not p.is_absolute() and bool(p.parts) and ".." not in p.parts, "Illegal input path")
    full = root / p
    require(full.resolve() == full and root in full.parents, "Unexpected symbolic link in input: " + str(p))
    return full


def raw(p, limit=CODE_LIMIT):
    p = Path(p)
    require(p.is_file() and not p.is_symlink() and p.stat().st_size <= limit, "Missing or oversized input: " + str(p))
    with p.open("rb") as f:
        data = f.read(limit+1)
    require(len(data) <= limit, "Input size changed while reading")
    return data


def hfile(p):
    return digest(raw(p))


def readj(p):
    def pairs(entries):
        data = dict(entries)
        require(len(entries) == len(data), "Duplicate JSON key")
        return data
    def number(s):
        v = float(s)
        require(math.isfinite(v), "Non-finite JSON value")
        return v
    return json.loads(raw(p), object_pairs_hook=pairs, parse_constant=number, parse_float=number)


def put(p, b):
    p.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
    with p.open("xb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())


def putj(p, x):
    put(p, canon(x)+b"\n")


def code_digests():
    src = sorted(CODE_ROOT.rglob("*.py")) + sorted(CODE_ROOT.glob("*.zsh"))
    return {p.relative_to(CODE_ROOT).as_posix(): hfile(p) for p in src if "__pycache__" not in p.parts}


def original_modules(kit_root):
    """Load only modules whose original source hashes match the owner's rich study."""
    kit_root = Path(kit_root).resolve()
    ext = child(kit_root, "extension")
    for name,expected in RELEASE.items():
        require(hfile(child(kit_root,name)) == expected, "Historical course release changed: " + name)
    for name, expected in EXTENSION.items():
        require(hfile(child(ext, name)) == expected, "Historical extension changed: " + name)
    for name, expected in ENGINE.items():
        require(hfile(child(kit_root, V12 + "/" + name)) == expected, "Qualified transport changed: " + name)
    # 'protocol' and 'rich_common' are absolute imports in the historical module. Bind them
    # to the verified root even when QA compares installations in a single interpreter.
    for name in ("protocol","rich_common","diagnostic_runner"):
        previous = sys.modules.get(name)
        if previous and Path(getattr(previous, "__file__", "")).resolve() != ext/(name+".py"):
            del sys.modules[name]
    sys.path.insert(0, str(ext))
    try:
        rc = importlib.import_module("rich_common")
        dr = importlib.import_module("diagnostic_runner")
        for m in (sys.modules["protocol"], rc, dr):
            require(Path(m.__file__).resolve() == ext/(m.__name__+".py"), "Unexpected module origin")
        require(dr.MODEL == MODEL and digest(dr.SYSTEM.encode()) == HISTORICAL_PROMPT, "Unexpected research interface")
        return rc, dr
    finally:
        sys.path.remove(str(ext))


def _source(kit, rich):
    kit, rich = Path(kit).resolve(), Path(rich).resolve()
    rc, dr = original_modules(kit)
    lockfile = child(rich, "diagnostic.lock.json")
    lock = readj(lockfile)
    require(digest(canon(lock)) == HISTORICAL_LOCK,
            "Original rich protocol differs from the reviewed export. Select the original course-v21/rich folder.")
    require(raw(child(rich, "diagnostic.lock.sha256"), 128).decode().strip() == hfile(lockfile),
            "Original rich lock sidecar differs")
    require(Path(lock["kit"]).resolve() == child(kit,V12) and lock["tool_cap"] == 2,
            "Restore the qualified v2.1 kit to the location originally frozen on this Mac")
    require(lock["reference_sha256"] == HISTORICAL_REFERENCE, "Rich lock has a different reviewed reference")
    refp = child(rich, "offline_only/reviewed_reference.json")
    require(hfile(refp) == HISTORICAL_REFERENCE, "Private reviewed reference differs from the owner export")
    manifest = child(rich, "runtime/cases.json")
    require(hfile(manifest) == lock["manifest_sha256"], "Original case manifest differs")
    expected = ["R%02d" % i for i in range(1, 6)]
    for cid in expected:
        raw(child(rich, "runtime/artifacts/" + cid + ".json"))
    _, cases = dr.inputs(rich)
    require([c["id"] for c in cases] == expected, "Expected the five reviewed cases R01 through R05")
    ref = readj(refp)
    require(set(ref) == {"schema_version","manifest_sha256","cases"} and ref["schema_version"] == 1 and
            ref["manifest_sha256"] == hfile(manifest) and [r["case_id"] for r in ref["cases"]] == expected,
            "Reviewed-reference manifest or case order changed")
    records = []
    for c, r in zip(cases, ref["cases"]):
        require(set(c) == {"id","kind","group","revision","split","artifact_sha256"}, "Unexpected real case fields")
        require(set(r) == set("case_id artifact_sha256 approved reviewer date reference_status acceptable_answers required_tools abstention_rule inspected limitations".split()) and
                r["reference_status"] == "REVIEWED" and r["approved"] is True and
                all(isinstance(r[k], str) and r[k].strip() for k in ("reviewer","date","inspected","limitations","abstention_rule"))
                and r["artifact_sha256"] == c["artifact_sha256"], "Missing review approval or artifact binding")
        definition = rc.REGISTRY[c["kind"]]
        require(r["required_tools"] and set(r["required_tools"]) <= set(definition["tools"]) and
                r["acceptable_answers"] and set(r["acceptable_answers"]) <= set(definition["hypotheses"]) | {"needs_human"},
                "Undeclared tool or diagnosis in source reference")
        records.append((c,rc.read_case_data(rich, c),r))
    return records, lock


def schedule_for(cases, profile, seed):
    require(profile in PROFILES and type(seed) is int, "Unknown profile or invalid seed")
    repeats, synthetic, _ = PROFILES[profile]
    rng = random.Random(seed)
    rows = []
    block = 0
    for cohort, n in (("real", repeats), ("synthetic", int(synthetic))):
        ids = sorted(k for k in cases if k.startswith("R" if cohort == "real" else "S"))
        require(len(ids) == (5 if cohort=="real" else (12 if synthetic else 0)), "Case set mismatches the profile")
        for repeat in range(1,n+1):
            case_order = list(ids)
            rng.shuffle(case_order)
            for cid in case_order:
                block += 1
                arms = list(ARMS)
                rng.shuffle(arms)
                for arm in arms:
                    pos = len(rows)+1
                    rows.append(dict(slot_id="T%04d" % pos, cohort=cohort, case_id=cid, group=cases[cid]["group"],
                                     repeat=repeat, block=block, arm=arm, planned_order=pos, max_calls=ARMS[arm]))
    require(sum(r["max_calls"] for r in rows)+2 == PROFILES[profile][2], "Schedule capacity mismatch")
    return rows


def csv_bytes(rows):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode()


def _mock_records():
    records = []
    for i, ordinal in enumerate((9,6,4,4,4),1):
        cid = "R%02d" % i
        data = fixture(ordinal, "MOCK_" + cid)
        case = dict(id=cid, group="mock_group_%s" % i, kind=data["kind"], revision="artificial_rehearsal",
                    split="mock", artifact_sha256=digest(canon(data)+b"\n"))
        refs = dict(case_id=cid, artifact_sha256=case["artifact_sha256"], reference_status="MOCK_FIXTURE",
                    acceptable_answers=[ORACLE[ordinal-1]], required_tools=GATE_TOOLS if ordinal>8 else LANE_TOOLS,
                    abstention_rule="Artificial owner-free rehearsal")
        records.append((case,data,refs))
    return records


def prepare_mock(run_dir, kit_root, profile="full", seed=SEED):
    """Always creates a MOCK campaign using wholly artificial case observations."""
    return _prepare(run_dir, kit_root, None, profile, seed)


def prepare(run_dir, kit_root, rich_root, profile="full", seed=SEED):
    require(rich_root is not None, "Owner's original rich root is required for research")
    return _prepare(run_dir, kit_root, Path(rich_root).resolve(), profile, seed)


def prompt_fingerprints(dr, case, data):
    import policy
    systems = {a: digest(policy.encode_packet(a,case,data,{},0,dr)["system"].encode()) for a in ARMS}
    probes = [digest(canon(packet)) for packet,_ in policy.probe_packets()]
    return {"arm_systems":systems, "qualification_packets":probes}


def _prepare(run_dir, kit_root, rich, profile, seed):
    kit = Path(kit_root).resolve()
    root = Path(run_dir).resolve()
    require(not root.exists() and profile in PROFILES and type(seed) is int, "Use a new run directory and a known profile")
    require(root != kit and kit not in root.parents and
            (rich is None or (root != rich and rich.parent not in root.parents)),
            "Choose an output location separate from the original course study and source kit")
    rc, dr = original_modules(kit)
    lock = None
    if rich is None:
        mode, records = "mock", _mock_records()
    else:
        records, lock = _source(kit,rich)
        mode = "fresh"
    if PROFILES[profile][1]:
        records += synthetic_cases(seed)
    cases = {c["id"]:c for c, _, _ in records}
    rows = schedule_for(cases, profile, seed)
    for c,data,r in records:
        rc.validate_data(data)
        require(c["id"] == r["case_id"] and c["kind"] == data["kind"], "Reference or case binding mismatch")
    root.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Stage everything beside the final location. A failed freeze never presents a partial protocol as ready.
    stage = Path(tempfile.mkdtemp(prefix=".preparing-", dir=str(root.parent))).resolve()
    try:
        putj(stage/"locations.json", dict(kit_root=str(kit),rich_root=str(rich) if rich is not None else None))
        putj(stage/"runtime/cases.json", list(cases.values()))
        for c,data,r in records:
            path = stage/"runtime/artifacts"/(c["id"]+".json")
            if mode == "fresh" and c["id"].startswith("R"):
                put(path, raw(child(rich, "runtime/artifacts/" + c["id"]+".json")))
            else:
                putj(path,data)
            require(hfile(path) == c["artifact_sha256"], "Projection bytes differ from artifact binding")
        putj(stage/"offline_only/references.json", {r["case_id"]:r for _,_,r in records})
        if rich is not None:
            put(stage/"offline_only/reviewed_reference.json", raw(child(rich, "offline_only/reviewed_reference.json")))
        put(stage/"schedule.csv", csv_bytes(rows))
        protocol = dict(schema_version=1, mode=mode, profile=profile, seed=seed, model=MODEL,
                        max_calls=PROFILES[profile][2], planned_slots=len(rows), max_hours=6, proposed_reported_usd=10,
                        arm_max_calls=ARMS, inspection_cap=2, real_repeats=PROFILES[profile][0],
                        source_lock_sha256=HISTORICAL_LOCK if lock else None,
                        source_reference_sha256=HISTORICAL_REFERENCE if lock else None,
                        historical_cli=lock["claude_cli"] if lock else None, qualification_binds_current_cli=True,
                        locations_sha256=hfile(stage/"locations.json"), registry_sha256=digest(canon(rc.REGISTRY)),
                        schedule_sha256=hfile(stage/"schedule.csv"), runtime_manifest_sha256=hfile(stage/"runtime/cases.json"),
                        reference_sha256=hfile(stage/"offline_only/references.json"), runner_sha256=ENGINE["engine/runner.py"],
                        adapter_sha256=ENGINE["engine/claude_adapter.py"], original_extension_sha256=EXTENSION,
                        original_prompt_sha256=HISTORICAL_PROMPT, prompts=prompt_fingerprints(dr,records[0][0],records[0][1]),
                        code_sha256=code_digests(),
                        prompt_binding="Additional action encodings, hybrid instructions, and two qualification prompts are bound by frozen policy source; per-call packet hash.",
                        truth="Reviewed or declared acceptable answer, all required successful inspections, and independently replayed trace.",
                        comparison=["B-A","D-C","C-A","D-B","D-F","(D-C)-(B-A)"],
                        example_selection="First verified real success per arm; first failure per category; first unresolved stress control.",
                        caps_policy="Reserve before invocation, budget across restart, no uncertain retries, 195s plus cleanup before deadline.",
                        cohorts="Keep real retrospective and synthetic control outcomes separate.")
        putj(stage/"protocol.json", protocol)
        put(stage/"protocol.sha256", (hfile(stage/"protocol.json")+"\n").encode())
        firstcase, firstdata, _ = records[0]
        example = dr.packet(firstcase,firstdata,{},2,3)
        plan = ("# Frozen overnight plan\n\nMode **%s**. Profile **%s**. Seed %d. "
                "%d research slots in %d matched four-arm blocks; %d cumulative permitted attempts including the two qualification probes. "
                "%d real slots and %d synthetic slots. Fixed checklist runs once per distinct case. "
                "An unresolved artificial double-failure case requires both receipts even to earn appropriate abstention.\n\n"
                "The first four-arm research block exercises each model representation and both finalization strategies. "
                "Keep all outcomes and their original slot IDs. A source or policy change needs a new campaign.\n\n"
                "## Approved example of an initial A packet\n\n```json\n%s\n```\n" %
                (mode, profile,seed,len(rows),len(rows)//4,protocol["max_calls"],sum(r["cohort"]=="real" for r in rows),
                 sum(r["cohort"]=="synthetic" for r in rows),json.dumps(example,indent=2,ensure_ascii=True)))
        put(stage/"PLAN.md", plan.encode())
        # Reserve the final name with mkdir: rename-over-directory may replace an empty directory on POSIX.
        root.mkdir(mode=0o700)
        for item in stage.iterdir():
            item.rename(root/item.name)
    finally:
        shutil.rmtree(stage)
    return load(root)


def _protocol(run):
    p = child(run, "protocol.json")
    require(raw(child(run, "protocol.sha256"),128).decode().strip() == hfile(p), "Overnight protocol hash mismatch")
    return readj(p)


def paths(run_dir):
    p = _protocol(run_dir)
    loc = child(run_dir, "locations.json")
    require(hfile(loc) == p["locations_sha256"], "Private locations changed")
    v = readj(loc)
    require(set(v) == {"kit_root","rich_root"}, "Unknown source locations")
    return Path(v["kit_root"]).resolve(), Path(v["rich_root"]).resolve() if v["rich_root"] is not None else None


def dr_for(run_dir):
    return original_modules(paths(run_dir)[0])[1]


def case_data(run_dir, c):
    cid = c["id"]
    require(isinstance(cid,str) and re.fullmatch(r"[RS][0-9]{2}",cid), "Unknown case ID")
    p = child(run_dir, "runtime/artifacts/"+cid+".json")
    require(hfile(p) == c["artifact_sha256"], "Frozen case artifact changed: "+cid)
    data = readj(p)
    require(data["kind"] == c["kind"], "Frozen data kind changed")
    original_modules(paths(run_dir)[0])[0].validate_data(data)
    return data


def references(run_dir):
    p = _protocol(run_dir)
    f = child(run_dir, "offline_only/references.json")
    require(hfile(f) == p["reference_sha256"], "Frozen offline scoring reference changed")
    return readj(f)


def load(run_dir, verify=True):
    root = Path(run_dir).resolve()
    p = _protocol(root)
    require(p["mode"] in ("mock","fresh") and p["profile"] in PROFILES and p["model"] == MODEL, "Unexpected protocol")
    kit, rich = paths(root)
    require((rich is None) == (p["mode"] == "mock"), "Mock or historical mode was changed")
    manifest = child(root, "runtime/cases.json")
    require(hfile(manifest) == p["runtime_manifest_sha256"], "Frozen case manifest changed")
    cases = {c["id"]:c for c in readj(manifest)}
    rows = schedule_for(cases,p["profile"],p["seed"])
    schedule = child(root, "schedule.csv")
    require(hfile(schedule) == p["schedule_sha256"] and raw(schedule) == csv_bytes(rows),
            "Frozen schedule changed")
    require(p["planned_slots"] == len(rows) and p["max_calls"] == PROFILES[p["profile"]][2], "Study limits changed")
    if verify:
        require(code_digests() == p["code_sha256"], "Installed overnight code has changed since freeze")
        rc,dr = original_modules(kit)
        require(digest(canon(rc.REGISTRY)) == p["registry_sha256"] and p["original_extension_sha256"] == EXTENSION and
                p["adapter_sha256"] == ENGINE["engine/claude_adapter.py"] and p["runner_sha256"] == ENGINE["engine/runner.py"],
                "Prior kit bindings changed")
        refs = references(root)
        expected = _mock_records()
        if rich is not None:
            expected, _ = _source(kit, rich)
            require(hfile(child(root,"offline_only/reviewed_reference.json")) == HISTORICAL_REFERENCE and
                    p["source_lock_sha256"] == HISTORICAL_LOCK and p["source_reference_sha256"] == HISTORICAL_REFERENCE,
                    "Original rich-science binding changed")
        require(p["prompts"] == prompt_fingerprints(dr,expected[0][0],expected[0][1]), "Model instructions changed")
        if PROFILES[p["profile"]][1]:
            expected += synthetic_cases(p["seed"])
        require(cases == {c["id"]:c for c,_,_ in expected} and refs == {r["case_id"]:r for _,_,r in expected},
                "Projected manifest or offline oracle differs from frozen inputs")
        for c in cases.values():
            case_data(root,c)
    return p,rows,cases

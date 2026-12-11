"""Owner-operated terminal entry to the archived, bounded diagnostic policy."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "demo" / "vendor"
TRACKS = ROOT / "demo" / "fixtures" / "tracking"
CLI_VERSION = "2.1.332"
MODEL = "claude-opus-5-5"
CLI_SHA256 = "5b8214f8f082f3187420b27b4063b9b4f4d9412cd66ea436d6d1966ad582700f"
TRACK_HASHES = {
    "R01": "43a46028b63e01025dd7bf857d6458174a5d1298034783f39f9e4eef2a60cbdf",
    "R02": "53f75cc8d530caae26f29a61d0e755543c2cd4b5a029967688893a10e76f9cf5",
    "R03": "267ada67a47a970b5f4805e9d5fedb37eac53550f845d14ecdc8d517df5794ac",
    "R04": "231ef8e35887fdc02380f8babea3eb94fee0f3113564503170760e56e3a38a50",
    "R05": "a9a278aabebbe0f2d953cae1d4b884e383c328b70569371dcd837753f4a9cb00",
}
LIMITS = {"A": 3, "B": 3, "C": 2, "D": 2}


def add_live(subparsers):
    p = subparsers.add_parser("live", help="Owner-only fresh Claude investigation, using a new output directory")
    p.add_argument("--case", choices=tuple(TRACK_HASHES), required=True)
    p.add_argument("--policy", choices=tuple(LIMITS), required=True)
    p.add_argument("--max-inspections", type=int, required=True)
    p.add_argument("--max-model-calls", type=int, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--authorize-fresh", action="store_true", help="Authorize this one bounded run using your local account")
    return p


def safe_output_path(path):
    """Allow ordinary relative paths while rejecting symlinks, including before a '..' component."""
    raw = Path(path)
    absolute = raw if raw.is_absolute() else Path.cwd() / raw
    cursor = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        if part == "..":
            cursor = cursor.parent
        else:
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError("Symlinked output path")
    return Path(os.path.abspath(absolute))


def save_new(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, sort_keys=True, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    if os.name == "posix":
        fd = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def read_bound(path, expected):
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("Unexpected file location")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Pinned source digest differs for " + path.name)
    return raw


def run_live(args):
    if not args.authorize_fresh:
        raise ValueError("Fresh execution requires --authorize-fresh. No calls reserved.")
    if args.policy not in LIMITS or args.case not in TRACK_HASHES:
        raise ValueError("Unknown case or policy")
    if args.max_inspections != 2 or args.max_model_calls != LIMITS[args.policy]:
        raise ValueError("Use the frozen two-inspection limit and arm-specific call cap (A/B 3, C/D 2).")
    out = safe_output_path(args.out)
    if out.resolve() != out or ROOT == out or ROOT in out.parents:
        raise ValueError("Choose a new output directory outside the release and its symlinks")
    out.mkdir(parents=False, exist_ok=False, mode=0o700)
    protocol = dict(mode="fresh", case=args.case, policy=args.policy, model=MODEL,
                    cli_version=CLI_VERSION, max_inspections=2, max_model_calls=args.max_model_calls,
                    case_sha256=TRACK_HASHES[args.case], started_utc=datetime.now(timezone.utc).isoformat())
    print(f"Fresh {MODEL} investigation on {args.case}, configuration {args.policy}: up to 2 inspections and {args.max_model_calls} model calls.", file=sys.stderr, flush=True)
    save_new(out / "authorization.json", protocol)
    reservations = []
    try:
        sys.path.insert(0, str(VENDOR))
        import policy
        import diagnostic_runner as dr
        import rich_common
        from protocol import loads
        read_bound(VENDOR / "engine" / "runner.py", policy.RUNNER_HASH)
        runner = rich_common.load_kit(VENDOR, "engine/runner.py")
        adapter = VENDOR / "engine" / "claude_adapter.py"
        read_bound(adapter, policy.ADAPTER_HASH)
        data = loads(read_bound(TRACKS / (args.case + ".json"), TRACK_HASHES[args.case]))
        rich_common.validate_data(data)
        exe = shutil.which("claude")
        if not exe:
            raise ValueError("CLAUDE_NOT_FOUND")
        with tempfile.TemporaryDirectory() as wd:
            version = subprocess.run([exe, "--version"], cwd=wd, env=runner.claude_environment(),
                                     capture_output=True, text=True, timeout=10, check=True)
        if not re.fullmatch(r"2\.1\.332(?: \(Claude Code\))?", version.stdout.strip()):
            raise ValueError("CLI_VERSION_CHANGED: qualify the new installation separately")
        cli = Path(exe).resolve()
        with cli.open("rb") as stream:
            observed = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                observed.update(chunk)
        save_new(out / "cli.json", {"version": version.stdout.strip(), "executable_sha256": observed.hexdigest()})
        if observed.hexdigest() != CLI_SHA256:
            raise ValueError("CLI_BINARY_CHANGED: run the source kit qualification before approving a new pin")
        if not os.access(adapter, os.X_OK):
            raise ValueError("ADAPTER_NOT_EXECUTABLE: restore the executable permission documented in README")
        policy.check_auth(runner)
        digest = policy.digest(protocol)
        case = {"id": args.case, "kind": data["kind"]}
        slot = {"case_id": args.case, "slot_id": "DEMO-" + args.case, "cohort": "real", "arm": args.policy}
        lock = {"model": MODEL, "adapter": str(adapter), "adapter_sha256": policy.ADAPTER_HASH}

        def call(packet):
            call_no = len(reservations) + 1
            if call_no > args.max_model_calls:
                raise ValueError("CALL_BUDGET_EXHAUSTED")
            save_new(out / ("call-%02d-reserved.json" % call_no), {
                "case": args.case, "call": call_no, "request_sha256": policy.digest(packet),
                "utc": datetime.now(timezone.utc).isoformat(),
            })
            reservations.append(call_no)
            answer, receipt = runner.model_turn(lock, packet)
            return answer, receipt, call_no

        trial = out / "trial"
        final = policy.execute_trial(trial, slot, case, data, dr, digest, call=call, mode="fresh")
        policy.verify_trial(trial, slot, case, data, dr, digest, mode="fresh")
        status = "stopped" if final["failure_category"] else "completed"
        result = {"mode": "fresh", "status": status, "verified": True, "case": args.case,
                  "reserved_model_calls": len(reservations), "final": final, "scoring": "not independently scored"}
        save_new(out / "result.json", result)
        if final["failure_category"]:
            raise ValueError("Fresh run stopped: " + final["failure_category"])
        return result
    except (OSError, ValueError, ImportError, subprocess.SubprocessError) as exc:
        if not (out / "result.json").exists():
            # Provider output is retained only in the original adapter's bounded receipt.
            message = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            save_new(out / "result.json", {"mode": "fresh", "status": "stopped", "reason": message,
                                           "reserved_model_calls": len(reservations)})
        raise

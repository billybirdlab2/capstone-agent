#!/usr/bin/env python3
"""Collect private ME295 recovery receipts. Python 3.8+, Git, no extra packages."""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

HOME = Path.home()
BRANCH = "lab4-iterative-grounding"
BASELINE = "ad6742e"
COLUMNS = ["source", "run_or_commit", "scene_or_split", "type", "local_path_or_member",
           "available", "hash_algorithm", "digest", "provenance", "gold_derived",
           "model_disclosure", "publication", "proposed_use"]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolved(path):
    return path.expanduser().resolve()


def inside(path, directory):
    return path == directory or directory in path.parents


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def git(repo, *args):
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                                timeout=120, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
        return result.returncode, result.stdout.decode("utf-8", "replace"), result.stderr.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, "", str(exc)


def commit(repo, ref):
    code, out, _ = git(repo, "rev-parse", "--verify", ref + "^{commit}")
    return out.strip() if code == 0 and re.fullmatch(r"[a-f0-9]{40,64}", out.strip()) else None


def save_command(cwd, command, dest, limit):
    stamp = now()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0")
    reason = None
    exit_code = None
    with dest.open("xb") as log:
        try:
            proc = subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                                  timeout=limit, stdin=subprocess.DEVNULL)
            exit_code = proc.returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            reason = str(exc)
            log.write(("\n[collector] " + reason + "\n").encode())
    return {"command": command, "started_utc": stamp, "ended_utc": now(), "exit_code": exit_code,
            "error": reason, "private_log": dest.name, "bytes": dest.stat().st_size, "sha256": sha256(dest)}


def inventory(rows, source, revision, kind, path, available, provenance, use, algorithm="", digest="",
              gold="unclassified", split="unclassified"):
    rows.append([source, revision, split, kind, str(path), available, algorithm, digest, provenance, gold,
                 "unreviewed / withhold", "unreviewed / withhold", use])


def record_local(rows, source, revision, kind, path, use):
    if path.is_symlink() or not path.is_file():
        status = "symlink; not read" if path.is_symlink() else "missing or inaccessible"
        inventory(rows, source, revision, kind, path, status, "named local path", use)
        return
    try:
        before = path.stat()
        # A summary larger than this bound can be checked separately near the source.
        if before.st_size > 8 * 1024 * 1024:
            inventory(rows, source, revision, kind, path, "present; over 8 MiB; not hashed", "named local path", use)
            return
        digest = sha256(path)
        after = path.stat()
        stable = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (
            after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
        inventory(rows, source, revision, kind, path, "observed" if stable else "changed during read",
                  "local read; not a sealed committed-prefix proof", use, "sha256" if stable else "",
                  digest if stable else "")
    except OSError as exc:
        inventory(rows, source, revision, kind, path, "read error", str(exc), use)


def clean_export(archive, temp):
    with tarfile.open(archive, "r:") as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] != "lab3_route_demo":
                raise ValueError("unexpected archive path")
            target = temp.joinpath(*path.parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(member) as src, target.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
            else:
                raise ValueError("archive contains unsupported non-regular member " + member.name)


def baseline_replay(args, out, baseline):
    path = out / "LAB3_REPRODUCTION.txt"
    if not baseline:
        path.write_text("BLOCKED: reference does not resolve to a local commit.\n", encoding="utf-8")
        return {"state": "BLOCKED", "reason": "baseline absent", "log": path.name}
    with tempfile.TemporaryDirectory(prefix="me295-replay-") as tmp:
        temp = Path(tmp)
        archive = temp / "demo.tar"
        code, _, err = git(args.course, "archive", "--format=tar", "-o", str(archive), baseline, "lab3_route_demo/")
        if code:
            path.write_text("BLOCKED: git archive failed\n" + err, encoding="utf-8")
            return {"state": "BLOCKED", "reason": "demo path absent or archive failed", "log": path.name}
        try:
            clean_export(archive, temp)
        except (OSError, ValueError, tarfile.TarError) as exc:
            path.write_text("BLOCKED: " + str(exc) + "\n", encoding="utf-8")
            return {"state": "BLOCKED", "reason": "unable to export clean replay", "log": path.name}
        demo = temp / "lab3_route_demo"
        entry = demo / "verify_replay.py"
        if not entry.is_file():
            path.write_text("BLOCKED: verify_replay.py absent from archived demo.\n", encoding="utf-8")
            return {"state": "BLOCKED", "reason": "replay entry point unavailable", "log": path.name}
        receipt = save_command(demo, [sys.executable, "-B", entry.name], path, args.timeout)
        pass_count = fail_count = 0
        with path.open(encoding="utf-8", errors="replace") as log:
            for line in log:
                pass_count += int(line.startswith("PASS "))
                fail_count += int(line.startswith("FAIL "))
        state = "FAILED"
        if receipt["exit_code"] == 0:
            state = "EXPECTED_14_CHECKS_REPORTED" if pass_count == 14 and fail_count == 0 else "CHECK_COUNT_DISCREPANCY"
        receipt.update({"reported_pass_lines": pass_count, "reported_fail_lines": fail_count, "state": state,
                        "commit": baseline, "entry_sha256": sha256(entry), "mode": "historical offline replay"})
        return receipt


def collect_course(args, out, rows):
    base = commit(args.course, args.baseline_ref)
    records = []
    owners = []
    for label, repo in [("course", args.course), ("research", args.research)]:
        head = commit(repo, "HEAD")
        info = {"repository": label, "local_checkout": str(repo), "head": head,
                "historical_commits": {ref: commit(repo, ref) for ref in ("5503ce8", "d7c0f7e", BASELINE, "15d0f92")}}
        if head:
            for key, command in [("working_tree", ("status", "--short", "--branch")),
                                 ("worktrees", ("worktree", "list", "--porcelain")),
                                 ("local_and_tracking_branches", ("branch", "-a")),
                                 ("recent_log", ("log", "-8", "--oneline"))]:
                code, stdout, err = git(repo, *command)
                info[key] = stdout if code == 0 else {"error": err.strip()}
            if info["historical_commits"]["15d0f92"]:
                owners.append(label)
                _, diff, _ = git(repo, "show", "--stat", "--format=%H%n%s", "15d0f92")
                info["earlier_iterative_commit_stat"] = diff
        records.append(info)
        inventory(rows, label, head or "", "checkout", repo, "observed" if head else "missing or no HEAD",
                  "git rev-parse", "inspect actual checkout")
    branch = commit(args.course, "refs/heads/" + BRANCH)
    worktree = args.course.parent / "capstone-agent-lab4"
    worktree_info = {"target_path": str(worktree), "target_exists": worktree.exists() or worktree.is_symlink(),
                     "branch": BRANCH, "branch_oid_if_exists": branch,
                     "action": "inspect existing worktrees/branch before creating; collector makes no checkout"}
    if base:
        code, tree, err = git(args.course, "ls-tree", "-r", "-z", base, "--", "lab3_route_demo/")
        if code != 0:
            inventory(rows, "Lab 3", base, "demo tree", "lab3_route_demo", "error", err, "resolve locally")
        for line in tree.split("\0"):
            if not line:
                continue
            metadata, member = line.split("\t", 1)
            _, kind, oid = metadata.split()
            inventory(rows, "Lab 3", base, kind, member, "committed", "git ls-tree of baseline",
                      "audit locally; qualify each field before runtime export", "git object ID", oid,
                      "potentially Gold-derived" if "/private/" in member else "unclassified", "historical")
    replay = baseline_replay(args, out, base)
    result = {"timestamp_utc": now(), "collector_python": sys.version, "repositories": records,
              "baseline_ref": args.baseline_ref, "resolved_baseline": base, "worktree": worktree_info,
              "baseline_replay": replay}
    write_json(out / "COURSE_STATUS.json", result)
    (out / "ITERATIVE_REPAIR_DIAGNOSIS.md").write_text(
        "# Earlier iterative repair\n\n" +
        ("Commit 15d0f92 resolves in " + ", ".join(owners) + ". Its changed-file summary is in COURSE_STATUS.json. "
         "Inspect the earlier diff, linked tests, run trace and promotion decision in the owning checkout. "
         "Record the exact first failed assertion or decision, its evidence ID and regression disposition. "
         "A commit lookup alone leaves the cause UNVERIFIED.\n" if owners else
         "BLOCKED. Commit 15d0f92 did not resolve in the specified local checkouts. Locate an authorized original "
         "or contemporaneous failure receipt. The failure cause remains unverified.\n"), encoding="utf-8")
    (out / "RECOVERY_AUDIT.md").write_text(
        "# Course recovery\n\nGenerated " + result["timestamp_utc"] + ".\n\n"
        "Baseline revision " + str(base or "unavailable") + ". Replay status " + replay["state"] +
        ". Read LAB3_REPRODUCTION.txt and confirm the individual checks, the 132 reviewed object-frames and "
        "the paired policy counts against the historical specification. An exit code cannot establish these counts. "
        "This is a clean export of the selected committed demo, using the current Python environment.\n\n"
        "COURSE_STATUS.json records Git state from each named checkout and the worktree collision checks. "
        "The inventory records source identities. Gold status and disclosure permissions require review. "
        "Locate the current course instructions, prior audit, frozen case split and actual predicate/learner inputs. "
        "N25 requires a separate collection on its authorized launcher.\n", encoding="utf-8")
    return replay["state"] == "EXPECTED_14_CHECKS_REPORTED"


# Hashes of the observer dependencies in the supplied N25 v1.12 release.
# The observation-only change below depends on that release's failure dispatch.
N25_OBSERVER_SOURCE = {
    "run.py": "ee3d1443f4f00cd4bc76fec4fc365ed7b21a0702c345576fd01bd4a3849d528e",
    "rapid_triage_v110.py": "ae12a2b46b91a208b0c27e1a16fcc446da229e3e6307f547b738301b0a75cbf2",
    "ubuntu.py": "0b3c414afde60b91db750e12be716f46ee874f47e127a8930ff2480613360074",
    "n25/__init__.py": "265f8c23d8192c011ee7a29199824f0dc9001eb0083a1106e63789c1f98c7baf",
    "n25/common.py": "442c9a4834e9c3c7e8db073e49423098affe2b1ddde8237afdba796667332061",
    "n25/diagnostics.py": "5152467557ae54b520b60c8a2cc6eadbb67066ebefa5e3c4a8253e28dc27611e",
    "n25/transfer.py": "3f704b8e553e0059b3c09f0067f484fe03d75880d9d5f3fffcb6b71c7c233064",
    "n25/rapid_triage_v110.py": "c3e1b72dcccb26ed1c7a0d51777bf8d502bc7db2b5e818b2966548e6731993f7"
}
OBSERVE = """import sys
import run
def skip_remote_bundle(*args, **kwargs):
    raise PermissionError("Read-only observation: remote diagnostic bundle disabled")
run.fetch_diagnostics = skip_remote_bundle
sys.exit(run.main(sys.argv[1:]))
"""
TRIAGE = """import sys
import rapid_triage_v110 as observer
observer.PYTHON_SELECT = 'export PYTHONDONTWRITEBYTECODE=1; ' + observer.PYTHON_SELECT
sys.exit(observer.main())
"""


def make_observer(release, private_copy):
    for member, expected in N25_OBSERVER_SOURCE.items():
        original = release / member
        if original.is_symlink() or not original.is_file() or original.stat().st_size > 2 * 1024 * 1024:
            raise ValueError("observer dependency inaccessible or unexpected: " + member)
        target = private_copy / member
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, target)
        if sha256(target) != expected:
            raise ValueError("installed observer differs from the audited v1.12 dependency: " + member +
                             ". Collect reviewed existing receipts from the actual release; no commands ran.")
    pointer = release / "LAST_ATTEMPT.json"
    if pointer.is_symlink() or not pointer.is_file() or pointer.stat().st_size > 1024 * 1024:
        raise ValueError("LAST_ATTEMPT.json absent or unexpected in selected release; use the original authorized launcher.")
    data = pointer.read_bytes()
    state = json.loads(data)
    fields = ("host", "run", "source", "output")
    if not isinstance(state, dict) or not all(isinstance(state.get(k), str) and state[k] for k in fields):
        raise ValueError("LAST_ATTEMPT.json missing required saved-attempt fields")
    (private_copy / "LAST_ATTEMPT.json").write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def wrapper_payload(path, required):
    # The original recorder may print other lines around its JSON.
    if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
        return None
    content = path.read_text(encoding="utf-8", errors="replace")
    for start in re.finditer(r"^\{", content, re.MULTILINE):
        try:
            candidate, _ = json.JSONDecoder().raw_decode(content[start.start():])
        except ValueError:
            continue
        if isinstance(candidate, dict) and all(k in candidate for k in required):
            return candidate
    return None


def observe_release(args, out, status):
    # The actual v1.12 status/results CLI updates a local pointer and recorder.
    # Its exception handler also requests a REMOTE diagnostic bundle. Isolate
    # the local writes and explicitly turn off that unrelated failure recovery.
    with tempfile.TemporaryDirectory(prefix="n25-observer-", dir=out) as tmp:
        private_copy = Path(tmp)
        try:
            status["saved_pointer_sha256"] = make_observer(args.n25_dir, private_copy)
        except (OSError, ValueError) as exc:
            status.update(collection_state="BLOCKED", reason=str(exc))
            return False
        dest = str(out / "wrapper-recorders-private")
        for name, command, file in [
            ("run.py status", [sys.executable, "-B", "-c", OBSERVE, "status", "--output", dest], "N25_STATUS_LOCAL.txt"),
            ("rapid_triage_v110.py --once", [sys.executable, "-B", "-c", TRIAGE, "--once"], "N25_TRIAGE_LOCAL.txt"),
            ("run.py results", [sys.executable, "-B", "-c", OBSERVE, "results", "--output", dest], "N25_RESULTS_LOCAL.txt")
        ]:
            receipt = save_command(private_copy, command, out / file, args.timeout)
            receipt["wrapper_action"] = name
            status["commands"].append(receipt)
    current = wrapper_payload(out / "N25_STATUS_LOCAL.txt", ("qualification", "run", "status"))
    coverage = wrapper_payload(out / "N25_RESULTS_LOCAL.txt", ("tracking_coverage", "run", "execution", "cases"))
    if current and status["commands"][0]["exit_code"] == 0:
        status["source_reported_status"] = {k: current[k] for k in (
            "status", "run", "phase", "controller_status", "qualification", "committed_frame", "full_cohort_started") if k in current}
    if coverage and status["commands"][2]["exit_code"] == 0:
        status["source_reported_results"] = {k: coverage[k] for k in (
            "run", "tracking_coverage", "execution", "gates", "measured_cases", "totals") if k in coverage}
    matched = current and coverage and current.get("run") == coverage.get("run")
    success = all(item["exit_code"] == 0 for item in status["commands"]) and bool(matched)
    status["collection_state"] = "WRAPPERS_EXITED_ZERO_REVIEW_OUTPUT" if success else "PARTIAL_OR_BLOCKED"
    status["reason"] = ("Inspect individual gate, frame and branch receipts. Wrapper completion does not establish a tracking outcome."
                        if success else "See each wrapper's exit code, expected JSON and run root. Preserve failures and unmatched snapshots.")
    return success


def collect_n25(args, out, rows):
    candidates = []
    downloads = HOME / "Downloads"
    if downloads.is_dir():
        candidates = sorted(str(p) for p in downloads.glob("N25*") if p.is_dir() and (p / "run.py").is_file())
    release = args.n25_dir
    status = {"observed_utc": now(), "release_candidates_only": candidates, "selected_release": str(release) if release else None,
              "commands": [], "qualification": "UNVERIFIED", "cohort_completion": "UNVERIFIED",
              "qualifying_inter_refresh_masks": "UNVERIFIED", "verified_frame_count": None,
              "root_supplied_by_owner": str(args.n25_root) if args.n25_root else None,
              "root_independently_verified": False}
    if release:
        for name in ("run.py", "rapid_triage_v110.py", "QUICKSTART.md", "AGENTS.md"):
            record_local(rows, "N25 release", release.name, "release member", release / name, "verify installed wrapper/version")
    receipts_ok = False
    if not release or not args.confirmed_read_only:
        status["collection_state"] = "NOT_RUN"
        status["reason"] = "Provide the exact authorized release and --confirmed-read-only after inspecting its documentation and dispatch."
    elif not release.is_dir():
        status["collection_state"] = "BLOCKED"
        status["reason"] = "Selected release directory inaccessible."
    else:
        receipts_ok = observe_release(args, out, status)
    if args.n25_root:
        root = args.n25_root
        for member in ("qualification/Q0.json", "qualification/Q1.json", "qualification/Q1_PROGRESS.json",
                       "qualification/STRESS_Q2_REPORT.json", "qualification/Q3.json", "SMOKE.json",
                       "STATUS.json", "PROGRESS.json", "SOURCES.json", "audit/COHORT_STARTED.json", "audit/QA_REPORT.json",
                       "numerical/RESOURCE_POLICY_REPORT.json", "numerical/resource_policy_by_scene_branch.csv",
                       "audit/RESOURCE_EXECUTION.json"):
            record_local(rows, "N25 run (owner-supplied root)", root.name, "named summary", root / member,
                         "verify run/branch/committed prefix against authoritative receipt")
    write_json(out / "N25_CURRENT_STATUS.json", status)
    (out / "RECOVERY_AUDIT.md").write_text(
        "# N25 observation\n\n" + status["observed_utc"] + ". " + status["collection_state"] + ". " + status["reason"] +
        "\n\nUse the root reported by the confirmed status command. Record last committed frame/PTS/hash per scene and branch, "
        "native visible non-refresh mask record if present, deferrals, failures, and scope of resource counters. Missing values are unknown. "
        "Time-stamped wrapper outputs can refer to different instants. Match run/release/commit IDs before joining evidence. "
        "Only previously committed immutable windows can be frozen. A heartbeat or a wrapper's zero exit is insufficient evidence. "
        "If tracking evidence is unavailable, use the spatial experiment and report the temporal blocker.\n", encoding="utf-8")
    return receipts_ok


def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="mode", required=True)
    c = subs.add_parser("course", help="snapshot local Git state and replay a clean export of Lab 3")
    n = subs.add_parser("n25", help="discover releases, or run only confirmed read-only N25 status wrappers")
    for sp in (c, n):
        sp.add_argument("--out", type=Path, required=True, help="new private receipt directory outside repositories and source data")
        sp.add_argument("--timeout", type=int, default=180, help="timeout in seconds for each wrapper/replay (default 180)")
    c.add_argument("--course", type=Path, default=HOME / "ME295/capstone-agent")
    c.add_argument("--research", type=Path, default=HOME / "helios-agent")
    c.add_argument("--baseline-ref", default=BASELINE, help="historical baseline ref, default ad6742e")
    n.add_argument("--n25-dir", type=Path, help="installed release whose wrapper dispatch the owner has checked")
    n.add_argument("--confirmed-read-only", action="store_true", help="owner confirmed release, authorization, and the three read-only invocations")
    n.add_argument("--n25-root", type=Path, help="optional authorized local mount of the run root already confirmed from status")
    args = p.parse_args()
    if args.timeout < 1:
        p.error("--timeout must be positive")
    if args.mode == "course" and (not args.baseline_ref or args.baseline_ref.startswith("-")):
        p.error("invalid baseline reference")
    out = resolved(args.out)
    protected = [resolved(HOME / "ME295/capstone-agent"), resolved(HOME / "ME295/capstone-agent-lab4"), resolved(HOME / "helios-agent")]
    for key in ("course", "research", "n25_dir", "n25_root"):
        value = getattr(args, key, None)
        if value is not None:
            value = resolved(value)
            setattr(args, key, value)
            protected.append(value)
    if any(inside(out, root) for root in protected) or any((a / ".git").exists() for a in out.parents):
        p.error("--out must be outside source directories and Git worktrees")
    os.umask(0o077)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        out.mkdir(mode=0o700)
    except FileExistsError:
        p.error("receipt directory exists; choose a new --out path to preserve previous evidence")
    rows = []
    good = collect_course(args, out, rows) if args.mode == "course" else collect_n25(args, out, rows)
    with (out / "SOURCE_INVENTORY.csv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(COLUMNS)
        writer.writerows(rows)
    print("Private receipts:", out)
    print("Read RECOVERY_AUDIT.md. Review/redact locally before sharing any excerpts.")
    return 0 if good else 2


if __name__ == "__main__":
    sys.exit(main())

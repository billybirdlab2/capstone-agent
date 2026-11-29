#!/usr/bin/env python3
"""Install the explicit Lab 4 allowlist into its own local Git worktree."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

BRANCH = "lab4-iterative-grounding"
BASE_REF = "ad6742e"
HERE = Path(__file__).resolve().parent
CODE = [
    "study.py", "recover.py", "handoff.py", "n25_probe.py", "install_course.py",
    "check_case.py", "geometry/score.py", "geometry/test_score.py", "geometry/README.md",
    "engine/runner.py", "engine/claude_adapter.py", "engine/test_runner.py", "engine/README.md",
    "historical/reanalyze_spatial.py", "historical/summarize_n25_v18.py", "historical/SPATIAL_REPLAY_PROTOCOL.md",
]
RESULTS = [
    "observed/results_by_policy.csv", "observed/run_summary.json", "observed/n25_v111_qualification.json",
    "observed/DEMO_EVIDENCE.html", "historical/LAB3_REPRODUCTION.txt",
    "historical/measured/historical_spatial_totals.csv", "historical/measured/historical_spatial_per_case.csv",
    "historical/measured/historical_spatial_paired_sign.csv", "historical/measured/spatial_provenance.json",
    "historical/v18/n25_v18_branch_coverage.csv", "historical/v18/n25_v18_saved_window_excerpts.csv",
    "historical/v18/n25_v18_provenance.json", "report/Lab_Report_4_Welch_Working.pdf",
    "report/Lab_Report_4_Welch_Working.docx", "PROJECT_STATUS.md", "OWNER_CHECKS.md", "START_HERE.md",
]
NOTES = """Proposed two additions for owner review:

README.md
## Lab Report 4
Run the local grounding-agent smoke test with `python3 lab4_agent/engine/test_runner.py`.
See [the Lab 4 instructions](lab4_agent/README.md) for the paired evaluation and data requirements.

LOG.md
## Lab Report 4 — implementation and evaluation
The local Lab 4 branch contains a bounded diagnostic runner, fixed comparison policies, separate outcome scoring, and reproducible historical analyses. The original Lab 3 clean-export replay passed 14 checks in the prepared course package. Before submission, record the run ID, actual fresh and repeat counts, completed comparisons, unresolved cases, owner verification, and submitted revision. Remove any pending item once its receipt exists.
"""


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *map(str, args)], check=True, capture_output=True,
                          text=True).stdout.strip()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def plain_path(path):
    for part in (path, *path.parents):
        need(not part.is_symlink(), f"Symlink in selected path: {part}")


def install(repo, worktree, include_results):
    repo = repo.expanduser().absolute()
    worktree = worktree.expanduser().absolute()
    plain_path(worktree)
    repo = repo.resolve()
    worktree = worktree.resolve()
    need(repo == Path(git(repo, "rev-parse", "--show-toplevel")).resolve(), "Supply the course repo root")
    need(repo != worktree and repo not in worktree.parents and worktree not in repo.parents,
         "Course repo and isolated worktree must have separate roots")
    base = git(repo, "rev-parse", "--verify", BASE_REF + "^{commit}")
    # The pinned revision must contain the known demo and verifier.
    git(repo, "cat-file", "-e", base + ":lab3_route_demo/verify_replay.py")
    branches = git(repo, "for-each-ref", "--format=%(refname)", "refs/heads/" + BRANCH).splitlines()
    exists = "refs/heads/" + BRANCH in branches
    if exists:
        git(repo, "merge-base", "--is-ancestor", base, "refs/heads/" + BRANCH)
    pairs = [(HERE / filename, worktree / "lab4_agent" / filename) for filename in CODE]
    readme_source = HERE / "COURSE_INSTALL.md"
    if not readme_source.is_file() and HERE == worktree / "lab4_agent":
        readme_source = HERE / "README.md"
    pairs.append((readme_source, worktree / "lab4_agent" / "README.md"))
    if include_results:
        pairs.extend((HERE / p, worktree / "lab4_agent" / p) for p in RESULTS)
    # Validate every named input before altering local Git metadata.
    for source, dest in pairs:
        plain_path(source)
        need(source.is_file(), f"Required kit file missing: {source.name}. Extract the complete kit.")
    if worktree.exists():
        need(worktree.is_dir(), "Requested worktree path is not a directory")
        need(Path(git(worktree, "rev-parse", "--show-toplevel")).resolve() == worktree,
             "Existing directory is not the exact Lab 4 worktree root")
        common = lambda r: (r / git(r, "rev-parse", "--git-common-dir")).resolve()
        need(common(repo) == common(worktree), "Existing worktree belongs to a different Git repository")
        need(git(worktree, "symbolic-ref", "--short", "HEAD") == BRANCH, "Existing worktree is on a different branch")
        git(worktree, "merge-base", "--is-ancestor", base, "HEAD")
    else:
        worktree.parent.mkdir(parents=True, exist_ok=True)
        if exists:
            git(repo, "worktree", "add", worktree, BRANCH)
        else:
            git(repo, "worktree", "add", "-b", BRANCH, worktree, base)
    # Check *all* collisions before copying. In-progress local changes are left for owner reconciliation.
    pending = []
    for source, dest in pairs:
        plain_path(dest)
        existing = dest.exists()
        if existing:
            need(dest.is_file() and dest.read_bytes() == source.read_bytes(),
                 f"Different existing file: {dest}. Inspect the diff; no existing file was replaced.")
            if source.name == "claude_adapter.py":
                need(os.access(dest, os.X_OK), f"Existing Claude adapter needs execute permission: chmod u+x {dest}")
        else:
            for parent in dest.parents:
                need(not parent.exists() or parent.is_dir(), f"Non-directory in destination: {parent}")
            pending.append((source, dest))
    for source, dest in pending:
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Publish a complete file without replacing an existing file even during a concurrent install.
        tmp = tempfile.NamedTemporaryFile(prefix=".lab4-copy-", dir=dest.parent, delete=False)
        try:
            with tmp, source.open("rb") as stream:
                shutil.copyfileobj(stream, tmp)
            os.chmod(tmp.name, 0o755 if source.name == "claude_adapter.py" else 0o644)
            try:
                os.link(tmp.name, dest)
            except FileExistsError:
                need(not dest.is_symlink() and dest.is_file() and dest.read_bytes() == source.read_bytes(),
                     f"Concurrent file conflict: {dest}")
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    print(f"Worktree {worktree}\nBranch {BRANCH} at {git(worktree, 'rev-parse', '--short', 'HEAD')}")
    print(f"{len(pending)} files added. {len(pairs)-len(pending)} already identical. Git index untouched.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=Path.home() / "ME295/capstone-agent")
    p.add_argument("--worktree", type=Path, default=Path.home() / "ME295/capstone-agent-lab4")
    p.add_argument("--include-results", action="store_true", help="Install explicitly listed owner-reviewed derived evidence and working report")
    p.add_argument("--print-notes", action="store_true", help="Print proposed README/LOG additions without changing files")
    args = p.parse_args()
    if args.print_notes:
        print(NOTES)
        return
    try:
        install(args.repo, args.worktree, args.include_results)
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.strip() or "Local branch ancestry, revision or worktree check did not pass."
        sys.exit(f"Install stopped: {message}")
    except (OSError, ValueError) as exc:
        sys.exit(f"Install stopped: {exc}")


if __name__ == "__main__":
    main()

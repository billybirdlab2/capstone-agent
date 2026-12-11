"""Execute the public examples and validate outcomes against the recorded configuration."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "reviewer_release"


def canonical_temp_environment():
    """Give offline child tests a real temporary-directory path, not an OS alias.

    macOS normally sets TMPDIR to /var/folders/...; /var is a symlink to
    /private/var. The sealed reviewer deliberately rejects paths traversing
    symlinks. Resolve the temporary *root* here instead of relaxing that guard.
    This affects only the offline child processes launched by this script.
    """
    env = os.environ.copy()
    temp_root = Path(tempfile.gettempdir()).resolve(strict=True)
    if not temp_root.is_dir():
        raise ValueError("Resolved temporary directory does not exist")
    env["TMPDIR"] = str(temp_root)
    return env


def run(script, *arguments):
    process = subprocess.run([sys.executable, script, *arguments], cwd=REVIEW, check=True,
                             stdout=subprocess.PIPE, text=True,
                             env=canonical_temp_environment())
    return json.loads(process.stdout)


def main():
    config = json.loads((ROOT / "config/offline_examples.json").read_text())
    sys.path.insert(0, str(REVIEW))
    from live_runner import MODEL
    if config["pinned_model"] != MODEL:
        raise ValueError("Example configuration and archived runner model pins differ")
    verifier = "demo/demo.py"
    result = run(verifier, "verify", "--release", ".")
    print(json.dumps(result, indent=2))
    tests = run(verifier, "test")
    print(f"{tests['tests']} original tests discovered; {tests['tests'] - tests['skipped']} passed, "
          f"{tests['skipped']} skipped.")
    for key in ("supported_diagnosis", "unsupported_diagnosis"):
        fixture = config[key]
        result = run(verifier, "execute", "--trace", fixture["trace"])["result"]
        if any(result[name] != fixture[name] for name in ("supported", "missing_required_tools")):
            raise ValueError(f"Diagnostic example changed: {fixture['trace']}")
        print(f"{fixture['trace']} supported={result['supported']}  missing={result['missing_required_tools']}")
    controls = run("extensions/challenge.py", "baseline")["summary"]
    if controls != config["designed_control_baselines"]:
        raise ValueError("Synthetic baseline results changed")
    print("Designed controls: " + json.dumps(controls))
    print("ALL OFFLINE REPRODUCTION CHECKS PASSED. New model calls: 0.")


if __name__ == "__main__":
    main()

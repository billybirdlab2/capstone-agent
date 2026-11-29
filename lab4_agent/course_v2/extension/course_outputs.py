"""File contracts for offline behavioral evaluations and candidate assembly."""
import csv
import hashlib
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

KIT_MANIFEST = "660f8210a850463beb473d5b9c24bd364373639bacc202e5f48ad66b3758f657"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def distinct(items):
    out = dict(items)
    require(len(out) == len(items), "Repeated JSON field")
    return out


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=distinct,
                      parse_constant=lambda x: require(False, "Nonfinite JSON number"))


def put(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


@contextmanager
def output_dir(out):
    """Build in a sibling directory; publish once. A failed build leaves existing runs alone."""
    out = Path(out).absolute()
    require(not out.exists() and not out.is_symlink(), "Output already exists: " + str(out))
    out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".lab4-build-", dir=out.parent) as staging:
        root = Path(staging) / "data"
        root.mkdir(mode=0o700)
        yield root
        require(not out.exists() and not out.is_symlink(), "Output appeared during build")
        os.rename(root, out)


def save_csv(path, keys, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def csvrows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify_kit(kit, work):
    """Only import code from the distributed, SHA-pinned v1.2 kit."""
    kit = Path(kit).resolve()
    require(digest(kit / "SHA256SUMS.txt") == KIT_MANIFEST, "Expected the exact v1.2 kit manifest")
    for line in (kit / "SHA256SUMS.txt").read_text().splitlines():
        sha, name = line.split("  ", 1)
        path = kit / name
        require(path.resolve() == path and digest(path) == sha, "v1.2 file mismatch: " + name)
    sys.path[:0] = [str(kit), str(kit / "engine"), str(kit / "geometry")]
    import runner
    import study
    require(Path(runner.__file__).resolve() == kit / "engine/runner.py", "Mixed runner imports")
    require(Path(study.__file__).resolve() == kit / "study.py", "Mixed study imports")
    plan = study.frozen(work)
    lock = load(work / "experiment.lock.json")
    require(lock["model"] == "claude-opus-5-5" and
            lock["adapter_sha256"] == digest(kit / "engine/claude_adapter.py"),
            "Study must be frozen against this qualified v1.2 adapter and model")
    require(digest(work / "offline_only/archived_counts.json") == plan["reference_sha256"],
            "Archived reference differs from the study plan")
    runner.get_inputs(work / "experiment.lock.json", "C03")
    return runner, study, plan

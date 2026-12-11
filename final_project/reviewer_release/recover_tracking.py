#!/usr/bin/env python3
"""Recover the five released numeric records from the original owner-held archives."""
import argparse
import hashlib
import importlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from live_runner import TRACK_HASHES, safe_output_path

REVISION = "0cf8503bbb7ae8d95555233dffe2b6d17f3ea471"
N25_GATE = "7004af816b8a0bf3fd93f1151bf6b5b4c9e45928397fd316bed4e342b57df1f6"
N25_FRAMES = "73f7e0bce9b7cc99f0fa0ddeb3f3fd295589162ac654846d35a103fd10a246f3"


def digest_file(path):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
        return h.hexdigest()


def recover(args):
    repo = args.repo.resolve()
    kit = repo / "lab4_agent"
    paths = ["lab4_agent/course_v2/extension", "lab4_agent/n25_probe.py",
             "lab4_agent/historical/summarize_n25_v18.py"]
    revision = subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"], text=True).strip()
    if revision != REVISION:
        raise ValueError("Use the recorded study revision")
    subprocess.run(["git", "-C", str(repo), "diff", "--quiet", "HEAD", "--", *paths], check=True)
    for p, known in ((args.qualification, N25_GATE), (args.diagnostics, N25_FRAMES)):
        if digest_file(p) != known:
            raise ValueError("Source archive differs from the recorded SHA-256: " + p.name)
    out = safe_output_path(args.out)
    if out.exists() or out.is_symlink() or out.parent.resolve() != out.parent:
        raise ValueError("Choose an unused output folder under an existing real directory")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(kit / "course_v2" / "extension"))
    builder = importlib.import_module("case_builder")
    pool = [builder.qcase(kit, args.qualification)]
    pool.extend(builder.temporal_cases(kit, args.diagnostics))
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        stage = Path(scratch)/"tracking"
        stage.mkdir()
        for (cid, expected), entry in zip(TRACK_HASHES.items(), pool):
            data = entry[3]
            builder.validate_data(data)
            raw = builder.canon(data) + b"\n"
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Source digest differs for " + cid)
            (stage / (cid + ".json")).write_bytes(raw)
        if len(list(stage.glob("*.json"))) != len(TRACK_HASHES):
            raise ValueError("Incomplete case set")
        out.mkdir()
        try:
            os.replace(stage, out)
        except BaseException:
            out.rmdir()
            raise
    print("All five numeric files match the historical case SHA-256 values.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("repo", "qualification", "diagnostics", "out"):
        p.add_argument("--" + arg, required=True, type=Path)
    recover(p.parse_args())

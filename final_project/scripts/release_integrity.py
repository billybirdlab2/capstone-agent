"""Check the public file manifests and the scientific files inherited from v1.2."""
import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "reviewer_release"
ORIGINAL_MANIFEST_SHA = "52403d7702dc8b5a3c038b70cf53352c9f147e54da76522f9bdd2c525195d243"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(base, manifest):
    entries = []
    for path in sorted(base.rglob("*")):
        relative = path.relative_to(base)
        if set(relative.parts) & {".git", "__pycache__"}:
            continue
        if path == manifest or path.name == ".DS_Store" or path.name.startswith("._") or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise ValueError(f"Unexpected symbolic link: {relative}")
        if path.is_file():
            entries.append(f"{sha(path)}  {relative.as_posix()}\n")
    return "".join(entries).encode("utf-8")


def verify_scientific_sources():
    original = ROOT / "provenance/HISTORICAL_REVIEWER_SHA256SUMS.txt"
    if sha(original) != ORIGINAL_MANIFEST_SHA:
        raise ValueError("Historical source inventory changed")
    retained = []
    for line in original.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        # The viewer, its documentation, and the public manifest verifier are revised.
        # Every historical numerical input, test, model policy and live runner is pinned.
        if (name.startswith(("evidence/", "demo/", "extensions/")) and name != "demo/validate.py"
                or name in {"live_runner.py", "recover_tracking.py", "validation/SOURCE_VERIFICATION.json",
                            "evidence_index.json"}):
            if sha(REVIEW / name) != digest:
                raise ValueError(f"Historical scientific source differs: {name}")
            retained.append(name)
    print(f"{len(retained)} original source, evaluation and evidence files match the historical manifest.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate both public-edition manifests")
    args = parser.parse_args()
    verify_scientific_sources()
    for base, name in [(REVIEW, "SHA256SUMS.txt"), (ROOT, "PUBLIC_RELEASE_SHA256SUMS.txt")]:
        manifest = base / name
        expected = inventory(base, manifest)
        if args.write:
            manifest.write_bytes(expected)
        elif manifest.read_bytes() != expected:
            raise ValueError(f"Public files differ from {manifest.relative_to(ROOT)}")
        print(f"{len(expected.splitlines())} public files verified against {manifest.relative_to(ROOT)}.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error))

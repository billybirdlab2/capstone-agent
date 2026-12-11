"""Build the offline viewer from portable numeric records and the completed review."""
import argparse
import csv
import json
from pathlib import Path


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inline_json(value):
    return (json.dumps(value, ensure_ascii=True, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def build(root, out):
    root = Path(root)
    ui = root / "ui"
    challenge = root / "extensions"
    with (ui / "reviewed.csv").open(encoding="utf-8", newline="") as stream:
        reviews = list(csv.DictReader(stream))
    challenge_tables = {key: load_json(challenge / filename) for key, filename in (
        ("input", "CHALLENGE_INPUTS.json"),
        ("reference", "CHALLENGE_REFERENCE.json"),
        ("baseline", "CHALLENGE_BASELINE_RESULTS.json"),
    )}
    app_data = {
        "EXECUTED": load_json(root / "demo/EXECUTED_TRACE_RECEIPTS.json"),
        "REVIEWS": reviews,
        "CHALLENGE": challenge_tables,
    }
    constants = "".join(f"const {name} = {inline_json(table)};\n" for name, table in app_data.items())
    template = (ui / "shell.html").read_text(encoding="utf-8")
    substitutions = {
        "<!--DATA-->": inline_json(load_json(root / "demo/data.json")),
        "<!--STYLE-->": (ui / "style.css").read_text(encoding="utf-8"),
        "<!--CHECK-->": (root / "demo/checker.js").read_text(encoding="utf-8"),
        "<!--APP-->": constants + (ui / "app.js").read_text(encoding="utf-8"),
    }
    for marker, value in substitutions.items():
        if template.count(marker) != 1:
            raise ValueError(f"Unexpected viewer template marker {marker}")
        template = template.replace(marker, value, 1)
    out.write_bytes(template.encode("utf-8"))


if __name__ == "__main__":
    default_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=default_root)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    build(args.root, args.out or args.root / "index.html")

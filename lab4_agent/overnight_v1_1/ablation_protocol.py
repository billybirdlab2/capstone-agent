#!/usr/bin/env python3
"""Public protocol interface. Run with --run-dir to verify immutable inputs without inference."""

import argparse
import sys
from pathlib import Path

from plan import (ARMS, ENGINE, EXTENSION, MODEL, PROFILES, SEED, case_data, code_digests, dr_for,
                  load, original_modules, paths, prepare, prepare_mock, references, schedule_for)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    args = parser.parse_args()
    protocol, rows, cases = load(args.run_dir)
    print("Immutable inputs verified. Mode %s, %d distinct cases, %d planned slots, cap %d." %
          (protocol["mode"], len(cases), len(rows), protocol["max_calls"]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError) as exc:
        print("Protocol verification blocked:", exc, file=sys.stderr)
        sys.exit(1)

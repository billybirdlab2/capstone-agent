#!/usr/bin/env python3
"""Independently replay a frozen campaign and display its offline score summary."""
import argparse
import json
from pathlib import Path

import reporting


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir",type=Path,required=True)
    args=parser.parse_args()
    try:
        files=reporting._privacy_check(reporting._outputs(args.run_dir.resolve(strict=True)))
        receipt=json.loads(files["VERIFICATION.json"])
        print(files["OVERNIGHT_SUMMARY.md"].decode())
        return int(receipt["status"]=="BLOCKED")
    except (ValueError,TypeError,KeyError,OSError,IndexError,AssertionError) as err:
        parser.exit(1, f"Offline verification blocked ({type(err).__name__}). Use collect for a preserved integrity notice.\n")


if __name__=="__main__":
    raise SystemExit(main())

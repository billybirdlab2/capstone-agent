#!/usr/bin/env python3
"""Export a fresh, integrity-checked snapshot from an existing campaign without inference."""
import argparse
from pathlib import Path

import reporting


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir",type=Path,required=True)
    parser.add_argument("--downloads",type=Path,help="Optional destination for the checked return ZIP")
    parser.add_argument("--reveal",action="store_true")
    args=parser.parse_args()
    try:
        path=reporting.collect(args.run_dir,downloads=args.downloads,reveal=args.reveal)
        return int(reporting.check_archive(path)["status"]=="BLOCKED")
    except (ValueError,TypeError,KeyError,OSError,IndexError,AssertionError) as err:
        parser.exit(1,f"Cannot create export ({type(err).__name__}). Preserve the original run directory.\n")


if __name__=="__main__":
    raise SystemExit(main())

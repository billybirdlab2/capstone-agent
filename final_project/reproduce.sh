#!/usr/bin/env sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
export PYTHONDONTWRITEBYTECODE=1
python3 scripts/release_integrity.py
python3 scripts/check_public_audit.py
python3 analysis/recompute.py
python3 scripts/test_temp_path_alias.py
python3 scripts/test_local_qualification.py
python3 scripts/reproduce_examples.py

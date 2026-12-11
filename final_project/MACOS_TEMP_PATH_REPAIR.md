# macOS temporary-directory regression repair

## What failed

A macOS run using Anaconda Python 3.9 completed the public preflight and source
verification, but 18 tests failed with `ValueError: Symlinked output path`.
All of those errors followed from the native macOS `/var/folders` temporary path:
`/var` is a symbolic link to `/private/var`. The original `safe_output_path`
correctly rejects paths containing symlinks, but treated the system-supplied
name for its temporary test workspace as if it were untrusted output.

## Scope of the change

- `scripts/reproduce_examples.py` now passes the *resolved temporary root*
  through `TMPDIR` to each offline demo subprocess. It does not rewrite actual
  research data, model prompts, recorded results, or allowed tool operations.
- `scripts/test_temp_path_alias.py` recreates the problem using a disposable
  symlink alias, runs the complete offline reproduction process through that
  alias and checks that arbitrary untrusted symlinks remain rejected.
- `reproduce.sh` includes the regression test, and `REPRODUCE.md` documents
  the standalone manual workaround.
- **The historical `reviewer_release/live_runner.py` security gate is unchanged.**
  All original scientific source hashes and archived receipts remain pinned.

## Verification procedure

```sh
python3 scripts/preflight_publication.py
./reproduce.sh
python3 scripts/release_integrity.py
```

If calling `reviewer_release/demo/demo.py test` directly on macOS, set
`TMPDIR` to the physical path first, as documented in `REPRODUCE.md`.
No fresh Claude calls, GPU processing or source-data modifications are needed.

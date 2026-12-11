# Reproduce the final project

## Full offline run

Use Python 3.9+ and a POSIX shell on a local copy. All imports for the study are in Python's standard library. Node.js enables one additional cross-language test. The scripts use the Python available as `python3`. A Git clone preserves the executable bits. If a ZIP extractor resets them, `sh reproduce.sh` runs the offline study directly.

```sh
bash reproduce.sh
```

**macOS temporary-directory compatibility:** macOS may point `TMPDIR` at
`/var/folders/...`, with `/var` being a system-managed symlink to `/private/var`.
The offline reproduction wrapper canonicalizes the temporary root for its
subprocesses, so the original security rule still rejects user-provided symlinks.
The included `scripts/test_temp_path_alias.py` reproduces that case with a
synthetic link and confirms the security check has **not** been weakened. For a
manual standalone invocation of the sealed `demo.py test` command, first run:

```sh
export TMPDIR="$(python3 -c 'import os, tempfile; print(os.path.realpath(tempfile.gettempdir()))')"
python3 reviewer_release/demo/demo.py test
```

This verifies the public tree, checks the inherited scientific files against the 128-entry historical reviewer inventory, verifies all 20 public human review rows, recomputes the paper tables, compares the numeric projection to source CSV/JSON, runs the test suite and exercises both supported and rejected diagnoses. The release contains only the subset of the historical archive needed for the final project. The two public manifests list the exact current files.

| Check | Expected result |
|---|---|
| Grounding cohort | 14 frames, 205 reviewed objects; location counts 32, 32, 33, 33, 36 across the five policies |
| Architecture cohort | 168 trials; 44 supported; 48 invalid JSON and 48 invalid menu |
| Original tests | 34 passed with Node, or 33 passed and one explicitly skipped without Node |
| Diagnostic receipt re-execution | 14 exported traces, 36 reconstructed request hashes and 26 numeric inspections; a middle-frame missing mask is supported; a plausible restart label missing the removal inspection is rejected |
| Review | 20 considered, 17 conclusive, three inconclusive |
| Four additional designed controls | Continuity-only 0/4, fixed native/export 3/4, fixed native/alignment 1/4, adaptive 4/4; adaptive rule designed after inspection |

## Inspect individual outputs

Run these commands **from the repository root**. The analysis reads the retained trial rows. The trace executor reruns the numerical inspections and checks the originally recorded decisions. The checklist executes a deterministic controller on the saved fixture. The final box example exercises the matching algorithm on synthetic coordinates.

```sh
python3 analysis/recompute.py --json
python3 reviewer_release/demo/demo.py execute --trace R02/iterative
python3 reviewer_release/demo/demo.py execute --trace T0001
python3 reviewer_release/demo/demo.py check --case R02
python3 reviewer_release/demo/demo.py check --case BOX-DEMO
```

`config/offline_examples.json` identifies the two executed traces, their expected support and the four challenge baselines. The original agent prompts and per-workflow budget rules are linked from the README. Raw historical detector geometry and complete provider message bodies are unavailable. Historical geometric totals use precomputed one-to-one matches; the box example is a separate, executable scoring test.

Open `reviewer_release/index.html` locally for the interactive version. To rebuild the public viewer and numerical projection byte-for-byte, use the following command with a new output directory outside the checkout. The rebuilt standalone subdirectory omits top-level project documents; the relative document links in the viewer resolve inside a full checkout.

```sh
python3 reviewer_release/demo/demo.py build --evidence-dir reviewer_release/evidence --out ../me295-rebuilt-viewer
```

## Optional fresh model run

[Fresh-model instructions](FRESH_MODEL_RUN.md) describe two separate routes. The historical runner preserves the exact original binary pin. The additive local qualification script records your installed CLI version and hash, checks two guarded format probes, and permits a separately authorized bounded trial with the original model and policy. It stops if the exact model or required CLI guards are unavailable. The published paper results remain frozen.

The offline suite also runs four focused tests of the new qualification wrapper with controlled local responses and zero provider calls.

## Paper

The four-page IEEE paper, its AI Use Declaration appendix, and editable LaTeX are in `paper/`. Reading the supplied PDF does not require TeX. The paper and project analyses can be consulted independently of the optional model service.

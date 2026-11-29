# Lab 4 local repository instructions

Use the checkout that contains the submitted `ad6742e` revision. That checkout has often been on the course Mac. The Ubuntu N25 launcher can supply the tracking status separately. Run the installer from the fully extracted delivery folder using Python 3.9 or newer.

```bash
python3 install_course.py
python3 "$HOME/ME295/capstone-agent-lab4/lab4_agent/engine/test_runner.py"
git -C "$HOME/ME295/capstone-agent-lab4" status --short --branch
```

The first command verifies that the named Lab 3 commit exists locally and contains the original verifier. It creates or resumes `lab4-iterative-grounding` in the separate worktree. It compares files byte for byte and stops on any differing destination. It stages nothing. For a different clone location supply `--repo` and `--worktree` with the two actual separate roots.

From the original extracted delivery folder, review the measured tables, demo, status, and working report. Once authorized to place those specific derived artifacts in the course checkout, run the following commands.

```bash
python3 install_course.py --include-results
python3 install_course.py --print-notes
```

Insert the proposed README and LOG paragraphs into the repository root documents and record the actual experiment results. The working report contains historical measurements and explicit pending work. Verify the final numbers, screenshots, claims and personal declaration before replacing the working draft. Keep private archives and owner-only run directories outside the course checkout. `git status --short` shows the unstaged changes for review. Commit only paths you have inspected.

## Reproducing the calculations

Run `python3 study.py --help` and `python3 engine/runner.py --help` from the extracted kit or this installed directory. The study input archives, original frames and independent reference labels belong on their authorized hosts. Use the extracted kit's START_HERE for the detailed operator sequence. The optional evidence installation includes a copy of START_HERE and the standalone working report.

The original archive checks for both historical analyses run independently with Python's standard library. Point the arguments at the exact locally downloaded files and give each command a new output directory.

```bash
python3 historical/reanalyze_spatial.py --source "$HOME/Downloads/DYLAN_ALL_BRANCHES_BOX_SCORES.zip" --submission "$HOME/Downloads/Supporting_Materials_FINAL.zip" --out "$HOME/ME295/lab4-spatial-recalculation"
python3 historical/summarize_n25_v18.py --diagnostics "$HOME/Downloads/N25_DIAGNOSTICS(5).zip" --out "$HOME/ME295/lab4-v18-recalculation"
```

The v1.8 calculation measures saved-frame coverage. Its archived frames and offline citation hashes do not measure physical tracking accuracy. Fresh model choices, receipts and repeated-run results have their own evidence flow in START_HERE.

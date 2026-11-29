# ME295 Lab Report 4 | Mac operator guide

The file to attach to the project conversation is **ME295_Lab4_Return_<UTC timestamp>.zip** in Downloads. The `collect --reveal` command selects this exact file in Finder. The ZIP can be created after setup, a failure, a partial study or a completed study. The same command later makes a new snapshot. The course submission candidate is a separate local folder.

## 1. Verify the package and prepare the study

Place the downloaded course kit in Downloads. Keep these three original archives there under their original names.

| File | What it supplies |
|---|---|
| Supporting_Materials_FINAL.zip | Lab 3 source, fixed decisions and independent reviewed-object counts |
| N25_Repaired_Full_Run_v1_12.zip | Authenticated historical v1.11 Q1 removal and restart receipts |
| DYLAN_ALL_BRANCHES_BOX_SCORES.zip | Six additional preselected development frames and their archived scores |

If available and authorized, also place `N25_DIAGNOSTICS(5).zip` there before step 5. It adds the saved temporal windows and positive technical control. Keep all raw input archives on your computer. CPU validation on the original archives is documented in validation/VALIDATION.md and validation/FIXED_REPRODUCTION.csv.

Paste into **Terminal on the Mac**:

```zsh
export PATH="$HOME/.local/bin:$PATH"
cd "$HOME/Downloads" &&
{ [[ -d ME295_Lab4_Course_Kit_v2_1 ]] || unzip -n -q ME295_Lab4_Course_Kit_v2_1.zip; } &&
cd ME295_Lab4_Course_Kit_v2_1 &&
python3 lab4.py test &&
python3 lab4.py setup
```

Safari may already have expanded the folder. The command works with either an expanded folder or an unopened ZIP under the name above. If the archive is missing, use the download link in the conversation and check its Finder name. If reopening Terminal, run `export PATH="$HOME/.local/bin:$PATH"` and `cd "$HOME/Downloads/ME295_Lab4_Course_Kit_v2_1"` again. Keep the extracted kit at its installed path through the study. Standard-library Python 3.9+ is sufficient. Your previously qualified Claude Code 2.1.332, model claude-opus-5-5 and v1.2 adapter are reused. A fresh transport probe is unnecessary on the unchanged setup.

Setup predeclares the audit and behavioral sample before new paid trials and produces 51 + 36 fixed records. It inventories named tracked predicate/ILP source candidates in the local research checkout if available. The private session is `$HOME/ME295/lab4-private/course-v21`. It inspects existing `study*` directories beside this session. When a single expanded, matching plan exists, it binds the session to that exact run. If multiple compatible studies are listed, rerun setup with `--work` followed by the intended existing absolute path. A study with three repeats or a differently pinned adapter stays separate. A compatible frozen study with its own history retains that history. Actual adapter bytes must still be accessible at the frozen path for live calls. Use `--archives` at setup only if your originals are in another directory.

## 2. Run one real case and inspect its receipt

```zsh
python3 lab4.py smoke --allow-fresh --max-model-calls 3
```

This is **one research trial on C03**. A valid selection or a valid escalation is a usable decision. Look at the printed observations, valid model decisions, additional tools and any usage returned by the CLI. For the integrated demo, look for a model inspection, its real tool result, and a later valid model decision that received it. The collect command searches every finished fresh stage for that sequence and checks it against replay.

If you see an invalid decision, authentication error, missing model, usage error or an incomplete stage, **go straight to step 4**. Preserve the first failed run and its timestamps. If Claude reports a generic success but the off-line independent score is low, keep that result and proceed. The course accepts a negative comparison. A valid immediate escalation by itself does not demonstrate a feedback loop.

## 3. Run the remaining primary study within your model allowance

Run the following if you accept a bound of up to 140 additional adapter calls. Check the actual C03 usage first. The bound counts invocations. A dollar amount depends on the returned token counts and provider pricing.

```zsh
python3 lab4.py main-study --allow-fresh --max-model-calls 140
```

| Stage | Cases / trial design | Maximum fresh calls |
|---|---|---:|
| smoke | C03, one iterative trial | 3 |
| diagnose | C09, one iterative trial | 4 |
| paired | 8 original frames × single and iterative | 32 |
| extra-paired | 6 additional frames × single and iterative | 24 |
| reliability | C01, C03, C04, C08 and C09 × 5 repetitions | 80 |
| Full primary | 55 fresh trials | 143 |

The single policy has one model decision and a deterministic final selection. Fixed1 matches its maximum spatial inspection budget. Fixed2 matches the iterative spatial budget. C09 is one retrospective qualification case. Its component evidence and the overall qualification status have different meanings. The audit reports the planned denominator, paired common-scored subset, failures, model/tool usage, reported costs, Wilson intervals and complete five-repeat groups.

For a smaller allowance or a short session, choose the individual authorized stages below. Each line is a separate batch. Completed healthy stages are recognized by the wrapper. Run collect whenever you finish a batch. If any individual command reports technical failure, preserve it and collect before deciding whether to proceed.

```zsh
python3 lab4.py stage diagnose --allow-fresh --max-model-calls 4
python3 lab4.py stage paired --allow-fresh --max-model-calls 32
python3 lab4.py stage extra-paired --allow-fresh --max-model-calls 24
python3 lab4.py stage reliability --allow-fresh --max-model-calls 80
```

Run `python3 lab4.py status` to see completed trial counts and sealed adapter attempts. To inspect a study stage's underlying source use the exact work directory printed by setup. Runs are exclusive. An interrupted or failed stage remains in its original location. Subsequent runs in that same stage are never silently retried.

## 4. Make the first upload

```zsh
python3 lab4.py collect --reveal
```

This requires no model call. The program writes and verifies the core tables and handoff, replays and analyzes the frozen study, exports the audit, runs deterministic behavioral tests, and builds a draft report/demo from the achieved evidence. Finder selects the timestamped outer ZIP. **Review its contents, then drag the original ZIP into this conversation, or use the attachment button, select it from Downloads and send.** The command does not initiate an upload or submit to CodeGrade. Send a provisional ZIP promptly if any evidence is missing. Continue the independent work below afterward.

| File in the return ZIP | How it is used |
|---|---|
| ME295_Lab4_Course_Return.zip | All scheduled case and policy rows, paired deltas, independent count joins, reliability and cost receipts, three types of redacted example trace |
| ME295_Lab4_Audit_Return.zip | Frozen 20-slot sample, independent transition checks, reliability intervals, sampled actual excerpts or explicit missing receipts, MAST review status |
| INTEGRATED_TRACE.json | A genuine checked model decision → tool result → subsequent model decision and final score, or an explicit absence |
| FAILED_MODEL_TURNS.json and CASE_CHECKS.txt | Bounded error categories/digests and case-level checks for C01, C03, C09, smoke and diagnose |
| behavioral/ | Archived known answers, synthetic faults, invariance, directional and trajectory results, plus any separately authorized perturbation results |
| rich/ | Availability and independently scored rich results when present |
| status/ and RETURN_STATUS.json | Course candidate gaps, study identity, environment, counts, input and owner-review status |

The private report, raw HTML, study directories, original archives, credentials, private reference maps, course templates and unrestricted logs stay local. You can give official templates separately in the conversation if permitted. In the event a later exporter fails after the core return ZIP was generated, Terminal prints the exact path to **ME295_Lab4_Course_Return.zip**. Attach that file and the error output, with personal paths redacted as needed. An integrity error is a reason to preserve the original records and investigate. If the primary report itself rejects a broken seal, send the specific error and `python3 lab4.py status` output instead of treating the damaged data as verified.

## 5. Complete the harder diagnostic and independent review

Prepare the private worksheet before reading diagnostic policy results. This step is independent of primary stages 2 and 3 and can start immediately after setup.

```zsh
python3 lab4.py rich-prepare &&
python3 extension/case_builder.py review-evidence --work "$HOME/ME295/lab4-private/course-v21/rich" &&
open "$HOME/ME295/lab4-private/course-v21/rich/offline_only/reference_review_completed.csv"
```

Read **extension/RICH_REVIEW.md**. Compare the source receipts with each case question. Enter the reviewed answer, required inspection(s), abstention rule, source scope, limitations, date and your own reviewer ID. Mark genuinely unresolved cases UNREVIEWED. Confirm permitted disclosure only after reviewing the actual numerical projection. Use the supplied vertical-bar code syntax. In Numbers, export the finished sheet as CSV to the same completed-sheet path. Keep both this file and the independent references private.

With all eligible input files the fixed ordering is the historical Q1 failure, a technical tracker control that retained native registration even when its objects reported no mask, then up to three separate development-scene windows. These scientific questions concern the source records and possible informative next inspections. Registered objects and visible masks are separate measurements. The API control establishes registration persistence in that scope. Without the optional diagnostics ZIP the authenticated Q1 case can still run on its own.

```zsh
python3 lab4.py rich-fixed
```

This freezes the reviewed source manifest, tool inventory, blind reference digest, prompts and budgets, runs the deterministic comparator and audits its output. It prints the actual fresh-call bounds. If rich sources can be disclosed and you approve their separate allowance, run the following **in order**. The two commands reserve at most 5 and 15 attempts with five eligible cases. Fewer cases use smaller actual bounds. If a rich policy fails, collect its results before issuing any further paid command.

```zsh
python3 lab4.py rich-live --policy single --allow-fresh --max-model-calls 5 &&
python3 lab4.py rich-live --policy iterative --allow-fresh --max-model-calls 15
```

Get a refreshed ZIP with `python3 lab4.py collect --reveal`. If the source or authority is missing, collect after rich-prepare. The availability report documents the precise evidence boundary. Sources added later require their own inventory and protocol.

The optional behavioral study permutes the action menu while holding evidence and budgets fixed. The deterministic version already runs during collection. To measure a stochastic effect, authorize up to 18 more calls.

```zsh
python3 lab4.py behavior-live --allow-fresh --max-model-calls 18
python3 lab4.py collect --reveal
```

## 6. Review sampled traces and complete the course materials

```zsh
python3 lab4.py review --reveal
```

Open `LOCAL_TRACE_VIEWER.html` beside the worksheet. Review the actual recorded steps and cause of each confirmed failure. Keep missing/unread rows marked accordingly. Follow **extension/MAST_REVIEW.md**. Edit the generated copy named `MAST_REVIEW_COMPLETED.csv`. The review command prints the exact absolute-path collect command for this file. Run that command to produce a new reviewed ZIP. Completing a row requires checking the evidence. You may return a partially reviewed sample. Cases with zero localization support under partial annotations belong in the scientific analysis even if all structural checks passed.

Review the local candidate and compare it to the official written-report and demo templates from **Lab_Report_4_Template**. Supply current CodeGrade instructions and any individual Lab 3 feedback separately. The builder consumes authorized optional inputs with these flags on `lab4.py collect`: `--templates DIRECTORY`, `--owner-review FILE`, `--mast-review FILE`, `--n25-status FILE`. Read **extension/SUBMISSION_REVIEW.md** for exact formats and readiness criteria. The actual official forms, evidence inspection, any discrepancies, scope of visual checks, authorship and repository access require human confirmation. A generated candidate can be used while these are pending. Review the actual C03, C01 and C09 outputs in CASE_CHECKS.txt. Record whether you examined original footage/masks or numeric receipts only.

To generate the owner-review JSON without writing JSON by hand, run:

```zsh
python3 owner_check.py
```

This asks which checks you actually completed, collects optional case notes privately, and prints the complete next collect command. Its optional `--report-template` and `--demo-template` arguments accept the two official files in the same local directory. Its optional `--formatted` argument accepts a directory containing the owner-verified FINAL PDF, DOCX and PPTX listed in extension/SUBMISSION_REVIEW.md. It also accepts `--mast-review` and `--n25-status` to combine all evidence in one return. Skip checks you have not performed.

For current tracking state, on the authorized Ubuntu launcher use the pinned v1.2 observer after confirming the installed v1.12 release and the saved attempt. The following targets the known Downloads layout and creates a new timestamped output each time.

```bash
cd "$HOME/Downloads/ME295_Lab4_Execution_Kit_v1_2" &&
python3 recover.py n25 \
  --n25-dir "$HOME/Downloads/N25_Repaired_Full_Run_v1_12" \
  --confirmed-read-only \
  --out "$HOME/ME295/lab4-private/n25-status-$(date -u +%Y%m%dT%H%M%SZ)"
```

Inspect the actual run/attempt, version, observed timestamp, gate states and errors. If available, verify scheduled/committed counts, last source frame/PTS/hash and non-refresh visible-mask numerator and denominator on the same branch and cutoff. Transfer only the reviewed status summary to your Mac. Source wrappers may contain private paths. Keep raw logs local. A historical release ZIP or heartbeat cannot establish the current cohort's outcome. If unavailable, leave the present-time result unverified and finish the report using the measured retrospective evidence.

## 7. Review local repository changes and the final submission

From the package root, after collecting a snapshot, preview the local source-only worktree update:

```zsh
python3 course_repo.py
```

After checking the preview and approving the local changes, run:

```zsh
python3 course_repo.py --apply &&
git -C "$HOME/ME295/capstone-agent-lab4" status --short --branch &&
git -C "$HOME/ME295/capstone-agent-lab4" diff --check
```

The base installer verifies the historical course revision, makes or reuses the isolated worktree and copies the original allowed source. The extension installer adds transport tests, extension programs, README/log guidance, data and readiness documents. Existing distinct files require reconciliation. The source-only repo reads the separately qualified full kit via `ME295_QUALIFIED_KIT`. The research originals and earlier reports remain outside the repo. Review the stage list, diff and relevant access settings. The owner handles explicit file staging, commit, publication, staff-access verification and submission. Send the actual branch URL, pushed hash and access result if they are to appear in the report.

The candidate folder path is printed by collect. Its requirement matrix, evidence map, completion status, component I/O demo, report content and observed gaps support migration into the real templates. Open the final rendered report and slides and inspect every page before course submission. Save the CodeGrade receipt separately. If a template, consent determination, live trajectory, fresh comparison or independent label is missing, retain its status in the report. A useful research conclusion can be that a fixed rule worked as well within the tested scope.

## Which files to send back

1. The newest reviewed **ME295_Lab4_Return_…zip**, or the first provisional one if anything fails.
2. Official written and demo templates and current submission instructions, if permitted; Lab 3 feedback if available.
3. Your observations from inspecting C01, C03, C09 and the richer trace. Include your scope and any disagreement. Numeric checks, semantic labels and visual validation have different evidentiary weight.
4. Current N25 reviewed summary if available, and the real repository URL/commit once published with authorization.

Do not wait for all four to send item 1. The measured ZIP gives enough detail to begin filling the report's methods, comparative results, reliability and failure sections.

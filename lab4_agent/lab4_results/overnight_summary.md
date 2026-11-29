# Overnight ablation

**Fresh campaign · COMPLETE**

168 of 168 planned research slots have verified traces. 168 slots started and 44 earned a supported outcome.

Protocol SHA-256 `39816b1d2fc9a860f4c3b0db24956bfd8dc13c21ef708b8c87ac8c2cc264d35d`. Model pin `claude-opus-5-5`.

Guarded qualification PASS. Four-arm pilot PASS. Recorded CLI 2.1.332 (Claude Code).

## Archived cases

|Arm|Planned|Verified|Supported|Format failures|Valid abstentions|Mean inspections¹|
|---|---:|---:|---:|---:|---:|---:|
|A|30|30|3|27|0|1.23|
|B|30|30|1|23|1|0.57|
|C|30|30|11|14|5|1.47|
|D|30|30|15|9|6|1.63|

¹Among verified slots. Arms A and B let the model finalize. Arms C and D let code finalize. A and C use action objects. B and D use menu indices.

The fixed checklist earned 5/5 supported outcomes on distinct cases and used 10 inspections.

|Contrast|Comparable blocks|Wins / ties / losses|Missing|Mean matched difference|
|---|---:|---|---:|---:|
|B-A|30|1 / 26 / 3|0|-0.067|
|D-C|30|8 / 18 / 4|0|+0.133|
|C-A|30|9 / 20 / 1|0|+0.267|
|D-B|30|14 / 16 / 0|0|+0.467|
|D-F|30|0 / 15 / 15|0|-0.500|
|(D-C)-(B-A)|30|9 / 17 / 4|0|+0.200|

Across 30 matched blocks, indexed hybrid supported success was lower than the fixed checklist (-0.500 mean difference). Retaining a planning model would require an endpoint or inspection benefit that justifies its observed calls and failures.

## Designed stress controls

|Arm|Planned|Verified|Supported|Format failures|Valid abstentions|Mean inspections¹|
|---|---:|---:|---:|---:|---:|---:|
|A|12|12|2|10|0|1.42|
|B|12|12|0|8|0|0.67|
|C|12|12|4|4|4|1.67|
|D|12|12|8|1|3|1.75|

¹Among verified slots. Arms A and B let the model finalize. Arms C and D let code finalize. A and C use action objects. B and D use menu indices.

The fixed checklist earned 12/12 supported outcomes on distinct cases and used 24 inspections.

The original checklist and ambiguity-aware checklist produced different terminal diagnoses on 1 synthetic cases. See the original-checklist diagnosis column in FIXED_BASELINES.csv.

|Contrast|Comparable blocks|Wins / ties / losses|Missing|Mean matched difference|
|---|---:|---|---:|---:|
|B-A|12|0 / 10 / 2|0|-0.167|
|D-C|12|4 / 8 / 0|0|+0.333|
|C-A|12|4 / 6 / 2|0|+0.167|
|D-B|12|8 / 4 / 0|0|+0.667|
|D-F|12|0 / 8 / 4|0|-0.333|
|(D-C)-(B-A)|12|4 / 8 / 0|0|+0.500|

Across 12 matched blocks, indexed hybrid supported success was lower than the fixed checklist (-0.333 mean difference). Retaining a planning model would require an endpoint or inspection benefit that justifies its observed calls and failures.

## Resources and failure review

Including probes, 330 calls were reserved and 0 have uncertain execution. 282 reservations have reported costs. Known reported subtotal (USD) is 2.194168.

Use PER_CASE.csv for all-repeat success, POLICY_SUMMARY.csv for denominator-specific rates, PAIRED_COMPARISONS.csv for equal-case and strict effects, and FAILURES.csv for individual slots. REPORT.html shows audited component inputs and outputs from the predeclared trace selection.

# Interpretation

This post-Lab-4 experiment reuses five owner-reviewed development cases from three historical diagnostic question types. Repetition measures run-to-run reliability on this fixed set. The synthetic cohort exercises designed edge cases. Its scores are reported separately.

The endpoint requires an accepted disposition, all required observations, and a replayed trace. A planned unresolved fixture can earn an evidence-backed abstention. A fail-closed invalid response is a technical failure. Unattempted and interrupted slots contribute zero supported successes to the strict scheduled rate. Their individual scientific scores are missing.

The tables show descriptive Wilson 95% intervals. Within-case repetition and nonrandom missingness limit inferential interpretation. Paired effects compare the same case and repeat; four-way complete blocks support the interaction. Rates are proportions. Reused fixed results are counted once per case in FIXED_BASELINES.csv. A and B may use three decisions, C and D two. Every arm can inspect at most twice. Resource totals are historical reported usage with explicit coverage. A reservation without a receipt may have incurred a charge.

Archive evidence supports conclusions about reported measurements on archived frames. Physical identity, tracking accuracy, GPU savings, deployment safety, ILP performance and general performance on industrial scenes require different evidence. Original Lab 4 observations remain a separate study. Human review of new MAST candidates is pending.

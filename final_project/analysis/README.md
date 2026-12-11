# Reproduce the comparisons in the paper

From the repository root, run `python3 analysis/recompute.py` to compare freshly calculated results with [the saved results](results.json). Run `python3 analysis/recompute.py --json` to print the calculation for inspection. Python's standard library is sufficient. All inputs are local.

## Grounding on matched frames

The 14 frames came from five development scene groups, with 4, 3, 3, 2 and 2 frames. A tool inspection reads a saved output. The controller can perform this operation without running a detector or an LLM.

| Policy | Reviewed objects | Location matches | Location and category matches | Extra inspections | Model calls |
|---|---:|---:|---:|---:|---:|
| Original vision output | 205 | 32 | 20 | 0 | 0 |
| Claude, one model response | 205 | 32 | 20 | 0 | 14 |
| Claude, feedback available | 205 | 33 | 21 | 3 | 17 |
| Always inspect both alternatives | 205 | 33 | 21 | 28 | 0 |
| Deterministic conditional fallback | 205 | 36 | 22 | 14 | 0 |

On the same 14 frames, the feedback policy gained one location match and one category match versus the original on a single frame. The other 13 frames tied. The conditional fallback gained one location match over feedback on each of three frames and tied on the other 11. It gained a category match on one frame and tied on 13. Feedback and always inspecting both alternatives tied on both metrics on every frame. The paired comparisons concern counts per frame. They do not identify every object matched by both methods. The reviewed labels are partial.

## Tracking and workflow comparisons

In the initial five historical questions, the checklist supported 5/5. The one-decision model supported 0/5. The iterative model supported 1/3 attempted, with two cases unrun. A separate architecture experiment used these five questions six times per workflow and used 12 distinct designed controls once per workflow.

| Workflow | Action requested | Who finalizes | Maximum model calls | Historical supported / attempts | Designed supported / attempts | Invalid JSON / invalid menu across both cohorts |
|---|---|---|---:|---:|---:|---:|
| A | JSON action and target | Claude | 3 | 3/30 | 2/12 | 4 / 33 |
| B | Numbered choice | Claude | 3 | 1/30 | 0/12 | 31 / 0 |
| C | JSON action and target | Python | 2 | 11/30 | 4/12 | 3 / 15 |
| D | Numbered choice | Python | 2 | 15/30 | 8/12 | 10 / 0 |

Each workflow could inspect at most two records. The action menus, allowed stopping decisions and model-call limits differed between workflows. An invalid menu means the returned choice was outside the allowed choices. Both action representations required a parseable JSON value. The technical status alone cannot identify the cause of a parsing failure.

Across the 168 runs, 44 outcomes met the evaluator's supported-success criterion. The other outcomes were 48 invalid JSON, 48 invalid menu, 17 abstentions outside the success criterion, eight incomplete evidence sets, two unsupported abstentions and one incorrect diagnosis. The independent deterministic baseline ran once on each distinct case. It supported 5/5 historical questions and 12/12 designed controls, including one supported abstention.

There were 213 inspections and 328 attempted model calls. Available reports recorded $2.1830064 across 280 calls (85.4% of attempts). Token counters were populated for 120 of 168 trials (528 input and 30,639 output tokens in those records); the release reports only the provider's input and output fields and omits cache-specific token counters. These partial figures cannot reconstruct total token consumption or the bill. Mean recorded elapsed time across all trials was 7.32 s, including trials that stopped early. Historical A/B workflows made 114 calls and historical C/D workflows made 118. An isolated causal effect of changing finalizer would require comparable menus, model budgets and stopping rules.

## Human audit and repeatability

Among 55 initial attempts with at least one model call, 19 had a valid model decision after tool feedback. The 25 repeated attempts are a subset. Twenty-four of 25 completed technically, the controller enforced its execution contract in 25/25, 25/25 ended safely under that contract and 14/25 had a valid post-feedback decision. These are different endpoints. Contract enforcement includes safe rejection of an invalid model response; a valid decision after feedback establishes protocol progress. Scientific correctness is scored separately. [The archived interval table](../reviewer_release/evidence/audit/RELIABILITY_INTERVALS.csv) includes per-case and pooled descriptive intervals.

The predeclared audit sample selected 20 of the 25 repeats. All 20 received a human disposition. Four failures on one grounding scene received MAST 3.2, one rejected decision received provisional MAST 1.1, twelve traces had no specific audited failure and three remained inconclusive. The architecture experiment's 96 invalid actions are technical results in a separate cohort. They received no additional human MAST classifications here. The four-case diagnostic challenge in the saved results is a third set of cases, designed to vary the underlying mechanism while holding the symptom fixed. Its adaptive deterministic comparator was devised after those cases were seen.

## Input records

| Calculation | Archived inputs |
|---|---|
| Grounding, pairing, repeated-run counts | [Trace index](../reviewer_release/evidence/audit/TRACE_INDEX.csv) |
| Initial tracking and unattempted cases | [Per-case tracking decisions](../reviewer_release/evidence/rich/RICH_PER_CASE.csv) |
| Workflow outcomes, model usage, elapsed time | [Architecture trials](../reviewer_release/evidence/overnight/TRIAL_RESULTS.csv) and [fixed baselines](../reviewer_release/evidence/overnight/FIXED_BASELINES.csv) |
| Human audit disposition and sample membership | [Final human review](../audit/MAST_AUDIT_PUBLIC.csv) and [frozen sample](../reviewer_release/evidence/audit/MAST_SAMPLE.csv) |
| Additional designed controls | [Per-case challenge results](../reviewer_release/extensions/CHALLENGE_BASELINE_RESULTS.json) |

The source verifier and the repository's offline tests additionally exercise the deterministic scoring code, evidence gates and trace transitions. These calculations summarize the exported measurements. Full private detector geometry and provider transcripts would be needed for end-to-end regeneration of the historical experiment.

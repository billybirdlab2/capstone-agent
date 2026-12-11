# Methods, results, and evidence guide

This companion to **Toward Automated Safety Rules from Industrial Video: Evaluating Claude for Evidence Investigation** supplies the definitions and trace locations behind the four-page paper. The research question is whether Claude can select useful existing object-location evidence and complete verifiable tracker investigations compared with explicit Python policies. The intended downstream application is evidence for worker–vehicle interaction research.

## 1. How the experiments fit together

The completed work consists of two separate investigations using recorded perception outputs. The grounding study chooses one detection source for a frame. The tracking study reads diagnostic records to answer questions about visible position evidence or acceptance status. The experiments test complementary prerequisites for safety analysis. They do not constitute one measured detector-to-tracker-to-safety-rule pipeline.

| Evidence group | Population | Purpose | Relationship to other groups |
|---|---|---|---|
| Grounding comparison | 14 development frames, 205 reviewed object instances, five scene groups | Compare whole-frame source choices using the same reference inventory | The zero-original-box image is included; a separate illustrative smoke execution is excluded from the matched trial totals |
| Initial tracking comparison | Five historical questions; fixed and one-turn policies attempted all five; iterative policy attempted three | Establish answerability and examine initial agent execution | Two planned iterative cases were unrun |
| Architecture comparison | Four agent workflows × (30 historical attempts + 12 synthetic controls) = 168 attempts | Compare action interfaces and final-answer authority as complete configurations | Historical questions repeat six times per workflow; controls run once per workflow |
| Fixed architecture baseline | Five historical questions and 12 synthetic cases, once each | Show what prescribed reads and deterministic interpretation achieve | Separate from the 168 agent attempts |
| Primary fresh series | 55 attempts | Retain original action/feedback evidence | Includes the following 25-repeat group |
| Repeatability group | Five selected cases × five attempts = 25 | Separate controller contract, technical completion, and valid feedback use | Included in the 55 primary attempts |
| Human reliability audit | 20 preselected traces across those 25 repeats | Classify observed failures and inconclusive evidence | Separate from the 168 architecture attempts |
| Conditional-inspection challenge | Four additional designed situations | Show how evidence-dependent second reads distinguish mechanisms | Separate from the 12 architecture controls; conditional Python rule written after inspecting all four; zero Claude calls |

The scene-group sizes in the grounding comparison are 4, 3, 3, 2, and 2 frames. Repeated attempts share case evidence; their counts describe run variability on the selected cases.

## 2. Agent input, state, actions, and evaluation

The archived model identifier is `claude-opus-5-5`. It is retained as a provenance pin. The runner supplies a structured case question, available actions, observations already read, and remaining call/read allowances. A request can inspect an allowed source, select an eligible observed source or answer, or request human review. The next packet contains observations from earlier reads. A controller checks each response against its current action menu, maintains the budget, and records its transition.

An inspection reads one stored result. In grounding it reveals an alternative set's status, count, and eligibility. In tracking it reveals a domain record such as restart status or a three-frame mask-visibility summary. Investigation tools are bounded read-only operations. Invalid actions stop execution and preserve the rejection. No industrial equipment is controlled by this workflow.

Independent evaluation uses references outside the agent's packet. These outcomes have different meanings:

| Outcome | What it establishes |
|---|---|
| A legal action | The requested operation is allowed in the current state |
| A completed execution | The program reaches the specified technical terminal state |
| A reviewed location match | A selected box meets the original overlap criterion for a reviewed object instance |
| A recorded visible mask | The tracker output contains a mask for that frame; its physical identity accuracy requires its own review |
| A supported tracking answer | The answer matches the frozen reference and the trace contains every required record |
| An accepted escalation | The reference allows human review for that situation and the required evidence has been inspected |

A concrete named tracking command is an object from the supplied menu, for example `{"action":"inspect","target":"inspect_restart","reason":"resolve_question"}`. The numbered interface returns a JSON integer that identifies an entry in the current packet. Entry numbers depend on the current menu, so they are bound to that particular request.

Sources: [`runner.py`](../reviewer_release/demo/vendor/engine/runner.py), [`diagnostic_runner.py`](../reviewer_release/demo/vendor/diagnostic_runner.py), [`policy.py`](../reviewer_release/demo/vendor/policy.py), and [`rich_common.py`](../reviewer_release/demo/vendor/rich_common.py). These include actual prompts, schemas, stopping logic, case definitions, and evidence checks.

## 3. Grounding: what Claude chooses and why it matters

A reviewed object instance is one object in one frame. The task chooses a complete saved set for a frame from the original vision method, SAM 2 refinement of that method's proposals, or independently proposed Grounding DINO boxes refined by SAM 2. This bounded choice makes policies directly comparable. It does not combine individual boxes across sources.

Claude receives only `status`, `count`, and `eligible` for observed sets. An eligible spatial set is available and contains a positive number of proposals. The frame, box coordinates, categories, and reference annotations are outside this decision interface. The source-selection experiment therefore evaluates decisions from operational summaries.

| Policy | Actual operation |
|---|---|
| Original output | Retain the initially supplied set |
| Claude, one decision | One model decision from the initial packet; the matched runs made no alternative read |
| Claude with feedback | Allow up to two inspections and three model decisions, passing each observed result into the next packet |
| Inspect both | Read SAM and DINO alternatives, then choose the largest eligible observed set, including the original set; ties preserve the first observed source |
| Conditional Python | Defer if the original source is unavailable; otherwise read SAM when the original count is positive and DINO when the count is zero; select that route if eligible, otherwise defer |

The single-decision implementation can request an inspection and then complete deterministically. Its actual matched records used zero inspections. This distinguishes the available policy behavior from what occurred in the reported run.

The original geometric evaluation used one-to-one matching at intersection-over-union at least 0.50. Location-and-category matching adds category agreement. The public archive preserves these historical match counts. A partial reviewed inventory measures coverage of its reference instances; proposals outside that inventory have unresolved correctness. The results do not estimate full-scene precision.

| Policy | Location matches /205 | Coverage | Location + category | Cached reads | Model calls |
|---|---:|---:|---:|---:|---:|
| Original | 32 | 15.6% | 20 | 0 | 0 |
| Claude, one decision | 32 | 15.6% | 20 | 0 | 14 |
| Claude with feedback | 33 | 16.1% | 21 | 3 | 17 |
| Inspect both | 33 | 16.1% | 21 | 28 | 0 |
| Conditional Python | 36 | 17.6% | 22 | 14 | 0 |

The beneficial feedback case began with an empty original set. Claude read the four-proposal DINO alternative and selected it, supplying one location-and-category match among 19 reviewed objects in that image. The matched trial used one inspection and two model decisions. Feedback and original outputs tied on the remaining 13 frames. The conditional policy gained over feedback on three frames for location matches, tied on 11, and lost on none. These results show a small source-choice improvement within an inventory where most reviewed objects remain unmatched.

A cached read and an LLM call have different execution costs. Three reads plus 17 model calls cannot be ranked as cheaper than 28 reads without comparable time and billing data.

Sources: [`results_by_case.csv`](../reviewer_release/evidence/primary/results_by_case.csv), [`results_by_policy.csv`](../reviewer_release/evidence/primary/results_by_policy.csv), and independently recomputed [`analysis/results.json`](../analysis/results.json).

## 4. Tracking: the questions and the evidence required

The five historical questions cover one run-level acceptance issue and four temporal-observability issues. A saved tracking configuration means one of the two recorded processing outputs being compared. Its refresh flags indicate initialization or renewed prompting; an intermediate frame is saved without such a refresh.

| Reader-facing question | Recorded facts | Required evidence |
|---|---|---|
| Which acceptance check kept the run blocked? | Removal checks passed at five capacities. Restart was `BLOCKED`, with reason `boundary_reproduction`; the overall gate stayed blocked. | Removal and restart records |
| Did an ID registration have a visible middle-frame mask? | Both configurations had registration counts 1,1,2 and mask counts 1,0,2 across three frames. | Both configuration summaries |
| Which configuration supplied masks between updates in the first saved window? | Initial mask counts 66/12; both configurations had zero masks in each of the two intermediate frames. | Both configuration summaries |
| The same question in a second window | Initial counts 67/41; both zero in the two intermediate frames. | Both configuration summaries |
| The same question in a third window | Initial counts 397/162; both zero in the two intermediate frames. | Both configuration summaries |

The removal and restart records report acceptance checks of those operations. The public records preserve statuses, capacities, and other recorded measurements, while full upstream test internals are outside the release. A blocked restart status identifies an unresolved acceptance stage; it does not by itself establish a tracker crash.

A supported answer requires the reference answer and every prescribed inspection. For the first question, naming the restart stage after reading only its record leaves the comparative investigation incomplete. Reading both records shows that removal passed while restart remained blocked. Each case's required-record list is fixed in its reference definition before scoring.

The initial checklist supported all five historical questions. One-turn Claude deferred on all five. Iterative Claude supported one of three attempted questions, two attempts stopped on invalid or failed decisions, and two planned cases were unrun. The successful investigation read both tracking summaries and distinguished retained registration from missing middle-frame masks.

Sources: [`RICH_PER_CASE.csv`](../reviewer_release/evidence/rich/RICH_PER_CASE.csv), the five fixtures in [`demo/fixtures/tracking`](../reviewer_release/demo/fixtures/tracking), and [`rich_common.py`](../reviewer_release/demo/vendor/rich_common.py).

## 5. Architecture results and resource accounting

All four agent configurations allow two inspections. Named-action variants return an exact JSON object from the current menu. Numbered variants return a JSON integer. In Claude-finalized variants, Claude selects inspections and submits a terminal answer. In Python-finalized variants, Claude selects inspections and a fixed evidence rule derives the answer after sufficient records have been collected. The Python finalizer does not fetch missing observations on the agent's behalf.

| Interface | Answer authority | Model-call cap | Supported historical /30 | Supported synthetic /12 |
|---|---|---:|---:|---:|
| Named JSON | Claude | 3 | 3 | 2 |
| Numbered menu | Claude | 3 | 1 | 0 |
| Named JSON | Python | 2 | 11 | 4 |
| Numbered menu | Python | 2 | 15 | 8 |

The fixed checklist is a separate once-per-case baseline: 5/5 historical and 12/12 synthetic. One synthetic checklist success is an appropriate escalation. The four groups of historical attempts yield 26/60 supported answers for Python-finalized workflows and 4/60 for Claude-finalized workflows. Interface, call cap, terminal options, and stopping behavior vary together, so this evaluates the tested complete configurations.

The 12 synthetic controls vary three families of evidence. Four cases have mask visibility in the first configuration, second configuration, both, or neither. Four vary whether identity registration and masks both persist, only registration persists, neither persists, or configurations disagree. Four vary removal/restart statuses, including a deliberately ambiguous simultaneous-failure case requiring human review. Stale-menu and malformed-number checks are separate software tests.

| Outcome across 168 attempts | Count |
|---|---:|
| Supported answer with all required observations | 44 |
| Rejected JSON response | 48 |
| Action outside the current menu | 48 |
| Uncredited deferral | 17 |
| Missing required observations | 8 |
| Unsupported abstention | 2 |
| Incorrect answer | 1 |

None of these 44 successes is an abstention. Rejection codes identify observed system-level failures; the available provider records do not support attributing every interruption uniquely to generation, adapter, or transport.

Aggregate resource records show 328 model-call attempts and 213 stored-record inspections. Cost records cover 280 calls and total **$2.1830064**. The recorded mean elapsed time is **7.316 seconds per trial**, including early stops. Token totals are present for 120 trials and are incomplete. These are partial historical accounting records, with their coverage stated, rather than a complete per-policy cost ranking.

Sources: [`TRIAL_RESULTS.csv`](../reviewer_release/evidence/overnight/TRIAL_RESULTS.csv), [`FIXED_BASELINES.csv`](../reviewer_release/evidence/overnight/FIXED_BASELINES.csv), [`build_controls.py`](../reviewer_release/demo/vendor/build_controls.py), and [`analysis/recompute.py`](../analysis/recompute.py).

## 6. Repeated runs and human audit

Among the 25 repeated attempts, controller-contract checks passed on 25/25, technical completion on 24/25, and valid model decisions after feedback occurred in 14/25. The controller checks include bounded transitions, source membership, and terminal/replay consistency. A safe rejection can pass those checks. A valid feedback decision can still select a set with no reviewed matches.

Descriptive 95% Wilson intervals are **80.46–99.29%** for technical completion and **37.07–73.33%** for valid post-feedback decisions. These summarize repeated behavior on selected cases.

The author reviewed 20 preselected attempts from this group, preserving five failures, 12 records with no specific audited failure established, and three inconclusive records. Four failures repeat the zero-match selection on one scene. The fifth is a response-parsing interruption. The three inconclusive records show a passed removal component and blocked overall acceptance, with downstream use unestablished. They remain inconclusive in the public CSV and the presentation.

MAST is the Multi-Agent System Failure Taxonomy, applied here to the relevant behaviors of one agent and its tools. The final human review assigns 3.2, no or incomplete verification, to the four unsupported spatial choices. The parsing interruption receives provisional 1.1, disobey task specification, with attribution unresolved. Both protective actions belong in the harness, the controller/checking code around the model.

The recorded severity/occurrence/detectability values are 3/3/2 and 2/1/1 respectively. Occurrence is computed over 17 conclusive reviews, giving 4/17 and 1/17. The complete scale and accepted review rows are in the [audit guide](../audit/README.md). Earlier AI proposals remain historical inputs and do not supersede the final human-reviewed rows.

Sources: [`reliability_trials.csv`](../reviewer_release/evidence/primary/reliability_trials.csv), [`RELIABILITY_INTERVALS.csv`](../reviewer_release/evidence/audit/RELIABILITY_INTERVALS.csv), [`MAST_SAMPLE.csv`](../reviewer_release/evidence/audit/MAST_SAMPLE.csv), and [`MAST_AUDIT_PUBLIC.csv`](../audit/MAST_AUDIT_PUBLIC.csv).

## 7. Separate four-case conditional-inspection challenge

Four constructed cases share the visible symptom of a registered ID without a mask. Their planted conditions are empty native output, export loss, a frame mismatch, and missing evidence. Successful completion requires the correct answer, its necessary records, and the specified next check.

| Policy | Evidence path | Supported /4 |
|---|---|---:|
| Continuity only | Aggregate continuity observations | 0 |
| Native then export | Always inspect the original output and export record | 3 |
| Native then alignment | Always inspect the original output and alignment record | 1 |
| Conditional Python | Read native output; inspect alignment if its frame differs from the requested one, otherwise inspect export | 4 |

The conditional rule was written after examining these cases and used zero model calls. Its value is explanatory: different causes call for different second observations. It establishes a scripted comparison for a future independent test of adaptive investigation.

Sources: [`CHALLENGE_INPUTS.json`](../reviewer_release/extensions/CHALLENGE_INPUTS.json), [`CHALLENGE_REFERENCE.json`](../reviewer_release/extensions/CHALLENGE_REFERENCE.json), and [`challenge.py`](../reviewer_release/extensions/challenge.py).

## 8. Interpretation and next evaluation

The evidence supports a limited beneficial intervention by Claude and stronger deterministic performance on the known cases. Sparse input summaries restrict what a grounding selector can infer. Reliable interpretation also depends on successfully gathering the observations that distinguish the case. Independent checks make those boundaries explicit.

For downstream worker–vehicle research, a retained ID without a mask marks an unobserved image location. Keeping that gap visible prevents a later analysis from treating every timestamp as measured. Image-level event timing and physical distance have different reference requirements; metric separation or speed needs a calibrated coordinate mapping and timing.

The next proposed experiment holds out whole capture sessions, freezes references and policies before evaluation, and gives Claude and scripts the same observations, inspection limits, and stopping rules. Its primary endpoint is correct answers with all required observations per attempted investigation. A separate downstream endpoint compares recovered shared-zone crossing intervals with independent human labels. See [PROSPECTIVE_EVALUATION.md](../PROSPECTIVE_EVALUATION.md).

## 9. Reproduction scope

The offline release recomputes archived summaries, validates exported actions and required-evidence checks, reruns deterministic policies, reconstructs synthetic controls, and tests the controller and scoring code. It requires no new model calls. Historical provider chains are represented by retained receipts and selected trace exports. Original recordings and full historical coordinates remain outside the public release. Complete regeneration of perception and all original geometric matches requires those original inputs.

New Claude experiments, if explicitly run, are separately labeled and stored outside the frozen evidence. Their executable and model qualification does not convert them into the historical experiment. Installation, replay, demo, and optional live instructions are provided in the repository README.

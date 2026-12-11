# Toward Automated Safety Rules from Industrial Video: Evaluating Claude for Evidence Investigation

William Welch · Caltech AM/ME/CE 295 · December 2026

The longer-term research objective is to automatically generate candidate safety rules from industrial video. A rule about workers and vehicles sharing a travel lane, for example, needs timestamped observations of who was present and how their positions changed. We evaluate whether Claude can help researchers investigate incomplete perception evidence before those interactions are analyzed.

Two separate archived studies test that question. In **grounding**, Claude chooses one previously computed set of boxes for a frame; reviewed objects measure the value of the choice. In **tracking**, Claude requests saved diagnostic records before answering whether object locations remain observable or which qualification check blocked a run. The two studies evaluate prerequisites for later safety analysis.

**[Read the final paper](paper/William_Welch_ME295_Final_Paper.pdf)** · **[Run and inspect the demo](DEMO_GUIDE.md)** · **[Reproduce the results](REPRODUCE.md)** · **[Methods supplement](paper/METHODS_AND_RESULTS.md)** · **[Result calculations](analysis/README.md)**

## Run from a fresh checkout

Use Python 3.9+ and a POSIX shell on macOS or Linux. The offline research workflow uses Python's standard library. Node.js enables one optional JavaScript parity test.

```sh
python3 --version
bash reproduce.sh
```

The command checks file integrity, recomputes the published comparisons, checks the 20 human audit records, executes the original 34-test suite, and reruns retained diagnostic decisions against the saved numerical tools. It ends with `ALL OFFLINE REPRODUCTION CHECKS PASSED. New model calls: 0.` With Node.js absent, 33 original tests pass and the browser parity test is explicitly skipped. Two additional regression tests check macOS temporary-directory handling, and four check the optional local-qualification safeguards using controlled responses.

Open `reviewer_release/index.html` in a browser for a self-contained interactive demonstration. It works offline. [Demo guide](DEMO_GUIDE.md) gives a short route through a useful inspection, a missing tracked position, and a correct answer rejected for incomplete evidence.

## What Claude sees and controls

1. Python supplies the research question, observations already read, remaining budget, and permitted actions. Grounding observations contain availability, eligibility, and candidate-box counts. Tracking observations contain numerical mask/registration summaries or qualification records.
2. Claude requests a listed inspection. Python checks that the action is valid and reads the corresponding saved measurement. The next prompt includes that observation and the updated history.
3. A grounding run selects one complete observed box set or defers. A tracking run returns an answer or human-review request; in the Python-finalized configurations, explicit rules interpret the observations Claude collected.
4. Independent evaluation checks the selected output. Grounding uses archived one-to-one matches with reviewed objects at IoU ≥ 0.50. A supported tracking answer requires the frozen reference conclusion and all records specified for that question. Invalid actions end the run without further tool execution.

The domain tools only read project fixtures. They execute no model-generated shell commands and have no physical control interface. Reference answers are withheld from the agent's decision packets. [Workflow prompts](reviewer_release/demo/vendor/policy.py), [tool implementation](reviewer_release/demo/vendor/diagnostic_runner.py), and [grounding controller](reviewer_release/demo/vendor/engine/runner.py) specify the actual contracts.

## Main findings

| Evaluated evidence | Result | Interpretation |
|---|---|---|
| 14 development frames, 205 reviewed object instances | Original boxes matched 32 locations; Claude with feedback matched 33; the conditional Python rule matched 36. | Adaptive selection helped on one frame. Most reviewed objects still lacked matched locations. Partial labels support reviewed-object coverage; they do not establish full detection precision. |
| Five historical tracking questions | The fixed checklist answered all five with required records. Initial iterative Claude completed one of three attempted questions; two scheduled questions were not run. | These known record-review tasks had an effective explicit solution. |
| Four architectures, 168 attempts | 44 supported answers; 48 invalid response formats and 48 unavailable-menu actions. Historical completion was 26/60 for Python-finalized and 4/60 for Claude-finalized configurations. | These are whole-workflow comparisons: action encoding, finalization, model-call caps, and stopping rules varied. |
| 20 preselected traces from a separate 25-repeat cohort | Five failures, 12 with no specific audited failure, three inconclusive. Four failures repeat one grounding scene. | The audit shows recurrent unsupported selection and one parsing interruption in this sample. |
| Four additional designed diagnostic cases | Continuity-only 0/4, native/export 3/4, native/alignment 1/4, conditional Python 4/4. | The conditional rule was written after inspecting these controls. It supplies a baseline for a future held-out agent comparison. |

Cached file inspections and model calls are reported separately because they represent different resources. The grounding feedback policy used three inspections and 17 model calls; the conditional rule used 14 inspections and no model calls.

## Reproduction scope

The public release recomputes archived result tables, re-dispatches numerical tracker inspections, checks ordered trace receipts, regenerates deterministic baseline decisions, and exercises the scoring software on synthetic coordinates. Source recordings, full historical box coordinates, and complete provider transcripts remain outside this release. The original detector/segmenter inference and all historical geometric matches therefore require the retained private research data. [Data origin and limits](DATA_ORIGIN_AND_LIMITATIONS.md) states the boundary for each claim.

Historical model: `claude-opus-5-5`. Historical transport: Claude Code `2.1.332`. An optional, separately recorded fresh investigation is described in [fresh model execution](FRESH_MODEL_RUN.md); it requires authorized access and successful local transport qualification. It contributes no results to the paper's frozen cohorts.

## Artifact map

| Course requirement or research artifact | Included location |
|---|---|
| Paper and AI Use Declaration | [Combined PDF](paper/William_Welch_ME295_Final_Paper.pdf), [editable source](paper/William_Welch_ME295_Final_Paper.tex) |
| Reproducible environment and commands | [requirements.txt](requirements.txt), [REPRODUCE.md](REPRODUCE.md), [reproduce.sh](reproduce.sh) |
| Model pin and representative run configuration | [offline examples](config/offline_examples.json), [historical live configuration](reviewer_release/live_runner.py) |
| Grounding and architecture results | [Analysis code](analysis/recompute.py), [machine-readable results](analysis/results.json) |
| Domain tools, action interfaces, prompts and stopping rules | [Grounding](reviewer_release/demo/vendor/engine/runner.py), [tracking](reviewer_release/demo/vendor/diagnostic_runner.py), [four workflows](reviewer_release/demo/vendor/policy.py) |
| Selected traces and reproducible tool receipts | [Executed traces](reviewer_release/demo/EXECUTED_TRACE_RECEIPTS.json), [20 sampled excerpts](reviewer_release/evidence/audit/excerpts/) |
| Human audit and failure protection | [Audit guide](audit/README.md), [public review](audit/MAST_AUDIT_PUBLIC.csv) |
| Tests | [Original acceptance tests](reviewer_release/demo/tests/), [macOS regression tests](scripts/test_temp_path_alias.py) |
| Provenance and scientific boundaries | [Data origin](DATA_ORIGIN_AND_LIMITATIONS.md), [source inventory](reviewer_release/SOURCE_INVENTORY.md), [readiness](READINESS.md), [agent limits](AGENT_LIMITS.md), [changelog](CHANGELOG.md) |
| Concrete next study | [Prospective evaluation](PROSPECTIVE_EVALUATION.md) |

The scientific source lineage begins at commit `0cf8503bbb7ae8d95555233dffe2b6d17f3ea471`. `provenance/` retains the historical inventory. `reviewer_release/SHA256SUMS.txt` and `PUBLIC_RELEASE_SHA256SUMS.txt` identify the files in this edition. The final publication's commit URL provides its immutable repository identity.

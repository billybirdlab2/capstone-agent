# Bounded grounding agent

Use `study.py` one directory above this file for the archived Lab 3 and N25 experiment. It converts the supplied archive to numeric, allowlisted route packets, freezes the study, schedules every comparator, and reads reference counts separately after execution. The commands below run the engine independently. Python 3.9 or newer and the standard library suffice for all offline operations. Run from the top of the kit.

## Check the installation

```bash
python3 -m unittest discover -s engine -p test_runner.py -v
python3 engine/runner.py demo --out "$PWD/synthetic-demo-01"
python3 engine/runner.py audit --run "$PWD/synthetic-demo-01/C01-run"
python3 engine/claude_adapter.py --preflight
```

The synthetic demo reads a spatial fixture, inspects SAM then DINO through a fixed policy, and selects the second inspected route. Its temporal fixture has two scheduled inter-refresh frames and zero visible inter-refresh frames on both branches. The predeclared checklist escalates. Both results are replayed without an external decision. The thirteen unit tests also exercise a scripted model *inside a test only*. Neither fixture nor script establishes a fresh research result.

The last command verifies local CLI flags and identifies the installed Claude version. It makes no model request or billing/account check. A missing CLI or unsupported restricted configuration produces a nonzero exit. The preflight can be run separately from all offline work.

## What the decision receives

The runtime process validates the frozen case manifest, then opens the initial route. Each model turn contains an opaque case alias, a task kind, previously observed numeric summaries, ordered prior actions and results, budgets and a finite list of allowed action/target pairs. Routes that have never been inspected contribute only their availability as possible lookups. Source paths, raw candidate geometry, free text, Gold counts, class labels, original file digests and local human labels stay outside the model packet. The model's action, enumerated reason, and opaque target must match the allowed schema. A selection requires an observation that passed the relevant structural rule. A failed inspection consumes budget and ends in human review. No model instruction is executed as code.

For a fresh turn the engine creates a new temporary working directory and calls a hash-pinned, owner-approved adapter without a shell. The included adapter requires the installed Claude CLI to support an empty tool set, an empty strict MCP configuration, a deny-all tools rule, no session persistence, a one-turn limit, and a custom system prompt. It uses safe mode if available on the installed CLI. Its alternative is bare mode with a pre-authorized API key already in the environment. Bare mode does not use subscription login. Check the active auth route before approving model spend. The adapter requires one successful CLI turn and an exact model identity in the CLI usage record. If your existing institutional launcher enforces additional restrictions, preserve that launcher. Adapt its response to the envelope below and pin its reviewed bytes before freezing a new study. Managed machine policies, including managed hooks, remain the workstation owner's responsibility. No live CLI or account was available in this workspace.

The adapter reads one JSON object on stdin and takes `--model EXACT_ID`. A successful response carries `model`, `decision` and `usage`. Decision fields are exactly `action`, `target` and `reason`. Allowlisted usage fields are `input_tokens`, `output_tokens` and `cost_usd`, all nonnegative when present. Cost is CLI-reported; input tokens exclude separate cache read/write counters. The engine counts adapter attempts, records rejection/timeouts and counts validated fresh decisions separately. A failed launch need not mean a billed provider call. Internal client retries are not independently metered by this runner. The history records the exact model packet and validated response contents, plus a digest of observed adapter stdout. Raw provider stdout, error text and unrestricted rejected model text are not saved in shareable artifacts. Keep actual bill/complete private transcripts only if approved and available. Record local CLI version alongside the lock; the pinned adapter hash does not pin the Claude binary or provider backend.

CLI references: [Anthropic CLI flags](https://code.claude.com/docs/en/cli-reference) · [Headless authentication and bare mode](https://code.claude.com/docs/en/headless).

## Schemas and measurements

The manifest accepts exactly `schema_version: 1`, `data_kind` (`research` or `synthetic_fixture`) and a nonempty `cases` array. Each case has an opaque `id` (`C` and digits), `group` (`G` and digits), `split` (`dev`, `retrospective`, or `prospective`), `kind` and `routes`. Each route has `file` under the manifest's `artifacts/` and its bytewise SHA-256. Prospective groups cannot also occur in another split. Course artifacts retain their original exposure even when regrouped.

| Kind | Runtime inputs | What a checked selection means |
|---|---|---|
| `spatial_summary` | Case-level projections with `case_id`, `route`, `source_sha256`, `status`, `prediction_count`, plus `kind` and `schema_version`. Missing/failed count is null. Three route names are native, sam and dino. | A hashed archived case-route record reported a nonempty output. A reviewed frame, bounding boxes or independently correct semantics are separate evidence. |
| `qualification` | The gate route and optional remove/restart routes, with `checks_passed`, `checks_failed`, `checks_blocked` in place of prediction count. All three must have known totals when the record is available. | A specific observed receipt recorded passed checks, no failed checks and no blocked checks. A selected sub-probe does not certify the enclosing gate. An unresolved aggregate escalates under the fixed checklist. |
| `spatial` | Both case and artifact carry the same frame index, source PTS in microseconds and original frame SHA-256. Each projection lists predictions with opaque ID, finite normalized `[x1,y1,x2,y2]` and frozen category integer (`-1` unmapped). | Original projected candidate IDs are preserved. The runner checks source projection digest, frame alignment, bounds, and nonempty output. Scientific scoring belongs after the seal. |
| `temporal` | Scheduled committed-prefix window with strictly increasing frame/PTS, per-frame source digest and source refresh flag. A route includes zero or more matching committed rows, native visible-mask counts and committed record hashes. Initial route is A, optional alternate is B. | The continuity action calculates coverage using scheduled and actually committed records separately. At least one native inter-refresh observation must report a visible mask for selection. It does not calculate physical object accuracy or regenerate mask pixels. |

For the last two types, run the demo to see complete, valid examples. Normalized field mappings and upstream source hashes must be validated against the original authorized data during extraction. For summary or qualification cases the runtime emits null frame, PTS and geometry. A compact projection's digest authenticates its bytes. An upstream digest alone does not demonstrate the adapter derived those bytes correctly.

The scheduler treats an initial artifact read as preprocessing. The spatial cap is two later tools; temporal cap is three. Each alternate route costs one, as does each temporal continuity inspection. A terminal selection/human-review response costs a decision turn for a model-driven policy. Single-decision uses at most one model turn, at most one investigation, then a frozen automatic selector. Iterative uses at most three decision attempts on a spatial case, four on a temporal/qualification case. No enforced quota causes the model to inspect extra routes. Inspect the first smoke's actual post-tool packet and accepted decision to establish that the two-step interaction really happened.

| Policy | Deterministic behavior |
|---|---|
| `native`, `sam`, `dino` | Select the named route if observed and structurally eligible. Missing, empty or invalid evidence escalates. |
| `conditional` | From native, inspect SAM on nonempty native output, otherwise DINO. Select that requested route if eligible. Failed/missing initial data escalates. |
| `fixed1`, `fixed2`, `fixed3` | A fixed ceiling and order, capped by task budget. Spatial order is SAM then DINO; qualification is remove then restart; native temporal order is continuity A, inspect B, continuity B. |
| Final fixed choice / single's automatic choice | Among observed eligible spatial summaries choose largest emitted count. With geometry choose highest mapped fraction and then distinct-box fraction. For temporal projections choose highest fraction of scheduled non-refresh frames with a reported visible native mask, then committed coverage. Qualification escalates on any observed failed/blocked/unavailable diagnostic; otherwise highest reported pass count wins. All ties retain the earliest observed route. These deterministic scores are observables, not Gold. |

## Run receipts and verification

`run --lock LOCK --case C03 --policy conditional --out UNIQUE_DIRECTORY` produces `steps.jsonl`, `facts.json`, `final.json`, and `seal.json`. A fresh run adds `--policy iterative --fresh` in place of `--policy conditional` and requires a lock frozen with the reviewed adapter and exact model. Output directories must be new. The freeze command validates all route projections in advance. An absent route can be omitted or represented by an explicit unavailable projection with an independently supported source receipt. Do not create missing records or counts without source evidence.

The result records the initial read, action count, cap, decision attempts, valid model decisions, scope, selected projection digest, and upstream source digest. The evidence export labels selected observations as structurally checked and semantically unreviewed. It grants no verified-predicate or hazard labels. Research references remain in the evaluator's own inputs. The accompanying archive study's scoring joins the selected route to historical offline matched counts. A fresh matching claim requires the actual source geometry and authorized independent reference.

The seal binds file bytes; the ordered receipt chain binds each step to the previous one. `audit --run DIR` recomputes receipts, action/target correspondence, terminal selection and accounting. `replay --lock LOCK --source ORIGINAL --out NEW` re-executes the selected tools with stored decisions, recomputes resulting observations, and compares terminal results. Replays incur zero fresh calls. These are integrity checks on trusted local storage, not signed timestamps or a defense against wholesale replacement by someone with write access. An incomplete/unsealed run is evidence of an interrupted attempt. Never overwrite evidence or count it as a successful trial.

## Remaining research work

Box-overlap and nested-instance interventions, native mask IoU/ID association, lifecycle and resource-analysis adapters, semantic adjudication and the fixed downstream ILP comparison require source-specific implementations and verified input. This runner implements count/provenance selection, a bounded numeric continuity measure, and qualification receipt analysis. Authentic original N25 detector/tracker branches retain their own gate requirements. A qualification diagnosis or a synthetic projection test does not pass those gates.

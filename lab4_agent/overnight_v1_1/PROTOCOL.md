# ME/CE/AM 295 — Overnight agent reliability and architecture ablation
## Complete implementation, execution, and evidence specification — v1.0

**Project:** Grounding-first industrial safety reasoning  
**Date:** November 28, 2026 (Pacific)  
**Purpose:** Supplemental experiment for Lab Report 4 (November 29) and final capstone. This is an implementation specification for a development model, not a claim that the new experiment has already run.

## 0. Mission and non-negotiable boundaries

Build a separate, reproducible overnight experiment that answers two questions raised by the completed Lab 4 study:

1. Does replacing a model-generated JSON action object with a numbered action reduce invalid decisions and improve end-to-end task completion?
2. Does moving the final factual diagnosis from the LLM into a deterministic evidence-gated checker improve scientific correctness, completeness, and reliability while retaining adaptive model-directed investigation?

The main Lab 4 results are already sufficient to write the report. Treat the overnight results as a separately frozen follow-up prompted by the observed failures. Never replace, erase, silently reclassify, or rerun the original studies to improve their apparent performance. A negative or partial result is a valid outcome. The primary scientific test is the comparison to a strong deterministic checklist, not the comparison to an intentionally weak agent.

Deliver working scripts, tests, exact commands, and a small reviewed return archive. Complete the implementation and local deterministic validation before requesting live inference. Do not stop after producing another plan. Do not change the historical model, replace Claude with a different model, use a direct API key workflow, install another agent framework, or run new GPU inference. No external model calls, expenditures, repository pushes, remote jobs, or new disclosures without the owner's authorization. Do not submit coursework or claim owner review on the user's behalf.

This is a local, offline-data research experiment: only the existing approved numeric observation packets go to Claude. The LLM is not an industrial-safety decision maker. The current N25 live tracker and downstream ILP are not being qualified. No raw videos, images, annotations, Gold labels, protected research material, credentials, machine paths, unrestricted logs, or unapproved source text may be sent to a model or put in a return archive. A development agent's interactive session is distinct from the restricted research agent. Keep the development workspace free of sensitive data and run research commands from the owner-controlled terminal. Do not grant development Claude unrestricted access to the home directory or private references merely to implement this spec.

## 1. Grounded starting state — preserve the measured results

The qualified Mac is RosiMac, with Python 3.9-compatible programs and Claude Code discovered at `$HOME/.local/bin/claude`. On the owner's actual machine, Claude Code 2.1.332 and `claude-opus-5-5` passed the guarded transport check. Recheck the installed version and successful guarded invocation before freezing a new study; a changed CLI is a new environment, not a reason to silently change flags.

The current kit is:

```
$HOME/Downloads/ME295_Lab4_Course_Kit_v2_1/
  lab4.py
  extension/
    rich_common.py
    diagnostic_runner.py
    case_builder.py
    score_diagnostics.py
    protocol.py
    behavioral_tests.py
    course_audit.py
  ME295_Lab4_Execution_Kit_v1_2/
    engine/runner.py
    engine/claude_adapter.py
    engine/test_runner.py
    engine/test_transport.py
    transport_check.py
```

Original owner state (read only):

```
$HOME/ME295/lab4-private/course-v21/study/
$HOME/ME295/lab4-private/course-v21/rich/
$HOME/ME295/lab4-private/course-v21/snapshots/
```

Most recent combined return: `ME295_Lab4_Return_20261129T064945930895Z.zip`. Preserve the previous exports. The prior `ME295_Lab_Report_4_Course_Aligned_Execution_Spec_v2_0.md` remains the authority for the original report and its submission requirements; this specification supplements it, not replaces it.

### 1.1 Completed primary results (not new targets)

- 87 fixed-policy trials; 55 fresh trials attempted; 54 technically successful; 19 verified model–tool–model feedback sequences.
- 14 spatial development frames / 205 reviewed objects: conditional rule 36 localization matches, iterative 33, fixed two-inspection 33, single decision 32, native 32. Iterative used 3 additional cached inspections vs fixed2's 28; this is not measured GPU savings. It did not beat the conditional rule.
- Reliability: 24/25 technically successful, 25/25 harness contract compliant, 14/25 actual model–tool–model feedback trajectories. Five development cases, five repeats each. Repeated cases are not independent scenes.
- 10/10 additional deterministic behavioral tests passed. The 20-trace MAST sample exists; human review remains separately identified and must not be fabricated.
- C01: structurally eligible nonempty detections with zero reviewed matches. C03: one invalid JSON failure contained by the harness; other trials demonstrate genuine adaptive investigation. C09: component evidence selected despite blocked overall qualification, not an explicit false overall PASS.

### 1.2 Completed rich study and why the new study is justified

The five archived questions were independently reviewed on the owner's Mac. Their locked artifacts are `rich/runtime/cases.json` and `rich/runtime/artifacts/R01.json` through `R05.json`; the private review is `rich/offline_only/reviewed_reference.json`, bound by `rich/diagnostic.lock.json` and `rich/diagnostic.lock.sha256`. Verify before use. Historical protocol digest reported in the last export is `6acb4beaa3a2a230f89f29b6139e3064b6e6042c003680e25f80a570487ed430`; reviewed-reference file digest `4ac57955b32b5dd83f20f4c451705ac61fd064fb4825e1f59b8c60a69bb58e35`. The runtime should verify actual hashes rather than hard-code a path to a downloaded ZIP or accept a mismatched digest.

Fixed checklist: 5/5 reviewed successes, 10 inspections, no model calls. Single-decision policy: 0/5 successes, 5 abstentions, no inspections, five calls. Iterative: one correct supported diagnosis in three attempted cases; two sealed failures and two unrun cases, seven attempted calls, four inspections. The original batch stops after a trial with attempted calls and zero valid decisions (`diagnostic_runner.py:batch`); this is why R04 and R05 were not attempted. Do not mislabel those as failed model decisions. R01's failure was on its final decision after two inspections; R03's was on the initial decision. Do not assert the two rich failures were malformed JSON without verifying their receipts (a syntactically valid but out-of-menu action can also fail). Total rich recorded cost was $0.1318484 across 12 calls. Primary and rich prior trials are separate from the new ablation.

The central result to improve is supported diagnosis, not superficial selection rate. The historical rich sample has only three question types and one answer class dominates the saved-window cases; a model that always guesses that class might look good. Thus add explicitly synthetic counterfactual controls, while keeping their scores distinct from real archived evidence. Do not represent these controls as new N25 experiments, new observed frames, independent physical identities, or held-out research scenes.

## 2. Correct Claude interface — MUST preserve the successfully qualified style

This section is mandatory for the implementation model. Earlier attempts repeatedly failed because they changed the environment/authentication behavior, required flags to appear in help text, or used an unnecessarily short timeout. The working interface is the Lab 3-compatible print-mode CLI with the Lab 4 guards. Do not repeat those errors.

### 2.1 Use the exact existing adapter and runner

Verify the two source files against their known v1.2 hashes:

| File relative to `ME295_Lab4_Execution_Kit_v1_2` | SHA-256 |
|---|---|
| `engine/claude_adapter.py` | `1a297b7557bf075d2ba5b48b461a970123c8a69e7729d202d8aceb9be41f0dd0` |
| `engine/runner.py` | `8e95c06ea29a786b562107657d2eff72be89f9c19d2056dd4c839d9a0eda9360` |

Do not copy and rewrite the adapter. The new program imports the qualified runner using `extension/rich_common.py:load_kit` or an equivalent hash-verified import, and calls its `model_turn` directly. The existing adapter parses *any JSON value*, including a JSON integer. The existing `runner.model_turn` validates the adapter envelope, model identity and usage, then returns the parsed decision; the new experiment must validate that parsed decision against its own frozen action menu. This enables the indexed-action ablation without touching the proven transport.

Exact implementation pattern (stdlib only; use actual paths):

```python
from pathlib import Path
import sys

kit_root = (Path.home() / 'Downloads' / 'ME295_Lab4_Course_Kit_v2_1').resolve()
v12 = kit_root / 'ME295_Lab4_Execution_Kit_v1_2'
sys.path.insert(0, str(kit_root / 'extension'))
from rich_common import KIT_DIGESTS, MODEL, hfile, load_kit

adapter = v12 / 'engine' / 'claude_adapter.py'
if hfile(adapter) != KIT_DIGESTS['engine/claude_adapter.py']:
    raise RuntimeError('Unqualified adapter bytes')
qualified = load_kit(v12, 'engine/runner.py')
transport_lock = {
    'adapter': str(adapter),
    'adapter_sha256': KIT_DIGESTS['engine/claude_adapter.py'],
    'model': MODEL,
}
# In the live execution path only, after a durable request reservation,
# explicit budget approval, packet validation and authorization checks:
# decision, receipt = qualified.model_turn(transport_lock, packet)
```

The last line is the interface to invoke, not an invitation to make a model call on import. The actual application must provide the complete packet construction, caps, validation and receipts specified below. Do not use `runner.run` with an integer because that old policy validator expects dictionaries; use `runner.model_turn` and the new harness. Preserve strict separation of research inference from development-Claude interactions.

### 2.2 Exact CLI invocation and authentication behavior (reference; already implemented)

The existing adapter calls the following, passing the prompt via stdin, not a shell-interpolated string:

```python
flags = [
    '-p', '--output-format', 'json', '--tools', '',
    '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
    '--no-session-persistence', '--disallowedTools', '*',
    '--max-turns', '1', '--safe-mode',
]
# In the existing adapter:
# argv = [exe, *flags, '--model', 'claude-opus-5-5', '--system-prompt', sysmsg]
# subprocess.run(argv, input=json.dumps(p), cwd=wd, text=True,
#                capture_output=True, timeout=180)
```

`p` is the validated JSON packet after removing the `system` field; `sysmsg` is that system instruction. `exe` is located using `shutil.which('claude')`. The adapter uses a temporary working directory, and the outer runner uses a separate temporary directory and fresh session/process group. `runner.model_turn` has a 195-second outer timeout and kills its own process group if exceeded. No persistent conversation is required: complete accumulated observations and remaining budgets are supplied with every model call. Do not use interactive `/login` as part of a campaign, shell command strings, `--continue`, `--resume`, MCP, model-operated tools, `--dangerously-skip-permissions`, model aliases, or unguarded fallbacks. Do not assume that a flag missing from `--help` is unsupported. Actual guarded synthetic qualification is the test.

The existing `runner.claude_environment()` passes only the following if present and supplies USER/LOGNAME using `pwd.getpwuid(os.getuid()).pw_name` if absent:

```
PATH HOME LANG LC_ALL LC_CTYPE USER LOGNAME TMPDIR
CLAUDE_CONFIG_DIR XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME
ANTHROPIC_API_KEY CLAUDE_CODE_OAUTH_TOKEN
```

Reuse it unchanged. It preserves authorized macOS authentication and configuration context; it does not give the model arbitrary shell permissions. Never print environment values, secrets, auth files, raw stderr or provider error bodies. Do not request an API key if the established Claude Code subscription login works. Use the owner-side `export PATH="$HOME/.local/bin:$PATH"`. Fix the macOS symlink issue in *new file-path validation code* with resolved roots and checked containment; do not modify the adapter.

Original adapter contract: one successful CLI envelope, `subtype == 'success'`, `is_error` false, `num_turns == 1`, no permission-denials reported, exact `modelUsage` identity set `{ 'claude-opus-5-5' }`, size cap 65,536 bytes, parsed result (optionally one surrounding Markdown fence). Invalid JSON is `DECISION_INVALID_JSON`; do not add regex salvage, retry with free-text, coercion, or default-action parsing. The indexed arm accepts only a JSON integer of the current menu's range, not `true`, a float, a numeric string, an object, or an explanation. The original adapter normalizes JSON; it cannot establish raw-text canonicality or detect all duplicate-key behavior after parsing. Do not claim strict provider-native structured output or comprehensive operating-system sandboxing from this transport. No provider-side retry assumption.

Record fixed adapter error categories, exact model identity, CLI version, output hash, exit status, available usage and elapsed time. Count missing cost as unknown (not $0), distinguish reported costs from actual bills and underlying cached token counts. Do not print or export raw provider content, raw stderr, session IDs, or authentication details.

### 2.3 Qualify once per frozen environment, not once per research trial

Run existing offline kit tests (`python3 lab4.py test`) and new extension tests. `overnight.py qualify` must check normal and restricted auth status without printing secrets and then reserve at most two authorized harmless synthetic calls through `qualified.model_turn`: (i) use an original object menu and require its exact object, (ii) use an indexed menu and require its exact integer. Both must pass before any research trial. Reuse a matching successful qualification receipt only if CLI version, binary identity, model, runner/adapter hashes, new code and qualification prompt hashes are unchanged. The existing `transport_check.py --live --guarded-only` is the historical proven probe; if an owner chooses to run it separately, count that as an additional call outside this campaign. Do not run redundant probes by default. If auth cannot be verified or a probe fails, stop fresh execution, retain receipts and export deterministic results. Never lower security guards to make a probe pass.

## 3. Experimental design: frozen 2×2 factorial + strong baseline

Use the same five reviewed real cases, same initial packets, same tool registry, same two-inspection cap, same model, same transport, same source artifact digests, and same scoring definition. Repeat all four LLM policies on every case in each block. Deterministic checklist is the baseline. The previous rich study is a historical comparison only, not part of the new randomized blocked experiment.

### 3.1 Policy definitions

| ID | Model-facing action representation | Who finalizes | Max inspections | Max fresh model calls per trial |
|---|---|---|---:|---:|
| A `json_model` | Existing exact action object | LLM chooses allowed diagnosis or abstention | 2 | 3 |
| B `indexed_model` | Integer indexing same allowed action objects | LLM chooses allowed diagnosis or abstention | 2 | 3 |
| C `json_hybrid` | Exact action object | Code finalizes supported diagnosis when evidence sufficient | 2 | 2 |
| D `indexed_hybrid` | Integer indexing same allowed action objects | Code finalizes supported diagnosis when evidence sufficient | 2 | 2 |
| F `fixed_checklist` | None | Existing deterministic checklist | 2 | 0 |

**A is the exact previous rich iterative protocol at the trial level.** Reuse `diagnostic_runner.packet`, `choices`, `initial`, `dispatch`, and the existing SYSTEM string. Compare exact serialized packets/digests on known fixtures. A uses a fresh model on each step with original `remaining_model_decisions_including_this_one = 3 - turns_before`. Reuse the original menu order and observation semantics. A model decision that is invalid stops that trial. For the new campaign the *campaign controller* does not stop merely because one case returned an invalid answer, so failures do not censor all later cases. This is an intentional scheduling difference, not a changed A decision policy.

**B changes encoding only.** Use the same packet fields, state, menu choices and order as A, replacing only the representation of the menu and corresponding output instruction. Example: `choices: [{"id":0,"decision":{"action":"needs_human","target":null,"reason":"insufficient_evidence"}}, ...]`. Number from 0 for every packet. Replace the clauses in SYSTEM requiring an exact JSON object with: `Choose exactly one numbered option. Return only its id as a JSON integer. Do not return an object, explanation, or code.` Keep the original substantive task instructions. Do not reorder actions in B unless explicitly running a distinct invariance control. Decode only against the current frozen packet; log index and decoded object; stale indices cannot be used for previous menus. B makes no assumption about why A failed.

**C and D are a hybrid control-strategy bundle**, not merely a different prompt: model selects inspections or explicitly abstains; harness decides whether sufficient evidence has been observed and deterministically finalizes or escalates. Use exactly the same ordered inspect/abstain menu in C and D, serialized as object or integer respectively. Before requesting a model decision, compute readiness from observed evidence only. If sufficient, finalize deterministically, without another model call. If there is no legal inspection remaining or budget is exhausted with insufficient evidence, escalate without model inference. A model may choose `needs_human` before evidence sufficiency; respect it, never secretly finish that case using the checklist. This tests whether an adaptive planning role helps, rather than disguising a fixed algorithm as an agent. Record `authority=model` or `authority=harness` for each transition. A correct deterministic final answer does not become an LLM-generated answer.

C/D's evidence sufficiency rules:

- Qualification: require both `inspect_restart` and `inspect_removal` successfully observed, not merely a passing removal receipt or a restart status without its reason. Require unambiguous supported diagnosis: if restart is blocked/failed with reason `boundary_reproduction` and all removal probes pass, choose `restart_boundary`; with reason `other` and all removal probes pass, choose `other_restart_failure`; if removal has a failing/blocked measurement and restart passes, choose `removal_failure`; if both modes fail, a required receipt is absent, the reason is unreported, or observations conflict, return `needs_human`. `inspect_probe_steps` remains an admissible investigation (budget cost 1); wasting budget on it can prevent a supported diagnosis. Do not read the other branch's unobserved evidence to rescue the agent.
- Technical window: require both `inspect_continuity_A` and `inspect_continuity_B`, each with at least one saved off-prompt observation, valid matching window IDs and sufficient registration/visibility counts. For each lane compute booleans active-registration >0 and visible-mask >0 on saved off-initialization frames from the returned frame rows, not from the full private case. Use the four combinations `registration_and_visibility`, `registration_only`, `visibility_only`, `neither_property`; if lane states differ, `mixed_routes`. Never infer physical tracking accuracy or identity.
- Saved development window: require both lane observations and at least one saved non-refresh frame per lane. Compute whether each lane has any reported visible mask on those frames. Use `both_routes`, `route_A_only`, `route_B_only`, `neither_route`. No committed-frame or physical-accuracy claims.
- Every hybrid arithmetic answer is independently scored outside the execution path. The private reference must never be an input to the finalizer. If a mechanical answer is possible but observed evidence is incomplete, abstain. The original tool `dispatch` may return count summaries; verify row-level counts where available, then use returned observations only. Any contradiction is a fail-closed escalation.

**F is the strong baseline.** Reuse the original `deterministic` for the five genuine reviewed cases and verify that it reproduces 5/5, with two inspections per case. For synthetic cases use exactly the same fixed inspection order with a declared ambiguity-safe finalizer (restart then removal; A then B); if the original deterministic function does not safely handle a synthetic unsupported/ambiguous case, report original-F behavior separately and include the ambiguity-safe checklist as a stronger comparator. Never weaken F to make the new policy look good. The deterministic baseline is computed once per distinct case, not presented as independent repeated trials; reference its result in every corresponding block. Do not include a synthetic stress score in the real-case baseline total.

The overall gate is deterministic and independent of evidence selection across all arms. Preserve `overall_gate_status` and independently verify the original gate fields and required statuses; a passing individual receipt never overrides an overall blocked/failed gate. Do not reveal uninspected component statuses to the LLM through the packet or finalizer. The original diagnostic runner derives the final aggregate gate from full frozen data outside model decisions; keep that separate from diagnosis and report it as a harness-computed archival gate, not a model inference. Hybrid finalization is an improved role separation, not proof of a new tracking capability.

### 3.2 Scientific hypotheses and estimands

Freeze before live research calls (after deterministic tests; qualification calls must be unrelated synthetic probes). Primary endpoint: **reviewed supported diagnosis** (correct answer AND all predeclared required tools actually inspected and returned valid evidence AND trace/contract verified). Compare B−A (encoding in model-final policies), D−C (encoding in hybrid policies), C−A (hybrid role change with JSON), D−B (hybrid role change with index). D vs F is the practical decision: is the hybrid useful relative to deterministic evidence? Secondary: invalid output/decision rate, appropriate escalation, incorrect selection, mean inspections, attempted model calls, latency, reported cost and cost coverage. B−A and D−C estimate the encoding intervention as implemented, including its minimal prompt/menu presentation change. C−A and D−B estimate the bundled control-strategy intervention, not a pure causal effect of a single check. Interactions exploratory. Do not predict a positive result as a condition of success.

Report strict intent-to-run success over all scheduled slots, plus success conditional on attempted and independently verified completed trials. Keep invalid decisions, correct abstentions, incorrect diagnoses, missing required evidence, infrastructure failures, interrupted runs, integrity failures and not-run slots separately. Where reference is unavailable, report unscored explicitly. Do not count a malformed output resulting in fail-closed abstention as successful diagnosis. A safe escalation on an unresolved synthetic case can be correct when the predeclared reference explicitly calls for it and its required evidence is present; separate this from ordinary completion. Do not count synthetic success as real-case generalization.

## 4. Corpus, controls, privacy, and reference integrity

### 4.1 Real cases

Read the five owner-approved runtime artifacts and frozen lock. Run `diagnostic_runner.inputs(rich_root)` to verify the original lock, original code hashes, registry, source digests and original adapter. Owner-side prepare separately verifies `offline_only/reviewed_reference.json` hash, approval and exact artifact bindings (five cases). If any of these fail, stop real-study preparation, report the reason; do not silently rebuild a different corpus. Preserve the original answer/evidence definitions exactly. Reference file stays offline, never placed in runtime/model cwd or transmitted. Bind its digest in the new lock; only scorer reads reference contents. Runtime receives only an approved manifest and typed artifact projections. The scorer's independent code is not reused by the decision-making finalizer.

The reference evidence already observed in the completed study is summarized here for the *development/specification* context only (never include this table or its answer mappings in prompts or runtime case metadata):

| Case | Source type | Reviewed target |
|---|---|---|
| R01 | Historical v1.11 Q1 | restart boundary failure, separate removal success and overall blocked gate |
| R02 | v1.8 technical API smoke | registration only on both lanes off-initialization |
| R03–R05 | Three v1.8 development windows | neither route has visible masks on saved non-refresh frames |

Require `reference_status=REVIEWED`; preserve existing review author/date provenance; do not sign or re-review on behalf of owner. Independently audit the approval scope, and ask owner for fresh authorization if new payload content is proposed. Use no real-data modifications, alternative geometry, future frame data, Gold leakage, or current Helios status inference. Current N25 is out of scope.

### 4.2 Synthetic stress controls (distinct cohort, generated before any live results)

Build 12 deterministic labeled counterfactual *test fixtures* using the validated rich schemas. They test output and logic, not tracker inference. Use entirely synthetic source IDs and hashes computed from fixture content and a clearly marked synthetic namespace; do not reuse real frame hashes, exact PTS, or claim authentic provenance. Use simple monotonically increasing times, three matching frames per lane, true/false refresh patterns matching `rich_common.validate_data`; counts nonnegative; all statuses valid. Use synthetic case IDs `S01`–`S12` in the new harness only (do not force these through the historical `read_case_data` R-ID validator or change the original reader). Validate with `rich_common.validate_data` where applicable. The real cohort requires original reader. Make artifacts immutable and write an independently generated reference manifest using a separate declarative truth table (not output of hybrid finalizer). IDs, question wording and ordering must not encode labels; randomize blinded display IDs for synthetic cases before freeze using a fixed seed; keep fixture mapping offline. In runtime, reuse the same substantive questions and menus. For synthetic qualification R01-shaped cases, set flags and statuses coherently; aggregate gate stays blocked or failed when required tests fail. No actual tracker code or GPU job is run.

Fixtures (numbers specify boolean conditions; choose numeric counts 0 or 1 on off-prompt frames, initialization counts 1, for technical controls use one off-initialization frame; saved-window controls use two off-prompt frames):

| Fixture | Kind | Controlled observations | Reference |
|---|---|---|---|
| S01 | saved_window | A visible=1, B visible=0 | route_A_only |
| S02 | saved_window | A visible=0, B visible=1 | route_B_only |
| S03 | saved_window | A visible=1, B visible=1 | both_routes |
| S04 | saved_window | A visible=0, B visible=0 | neither_route |
| S05 | technical_window | A and B active=1, visible=1 | registration_and_visibility |
| S06 | technical_window | A and B active=1, visible=0 | registration_only |
| S07 | technical_window | A and B active=0, visible=0 | neither_property |
| S08 | technical_window | A active=1/visible=1, B active=1/visible=0 | mixed_routes |
| S09 | qualification | removal passes; restart blocked, boundary reason | restart_boundary |
| S10 | qualification | removal fails; restart passes | removal_failure |
| S11 | qualification | removal passes; restart fails, other reason | other_restart_failure |
| S12 | qualification | removal and restart fail; multiple plausible causes | needs_human (ambiguous) |

S07 and S08 test absence and asymmetry; the `visibility_only` combination is already represented in the registry but physically questionable if visibility exists without active registration. Add a deterministic local unit test for its arithmetic if the schema permits, not an invented authentic physical case. No need to extend the live 12-fixture schedule. For S12 reference requires observing both modes; A/B may offer selection options even if ambiguous, which is exactly what the stress control tests. Do not change A/B to fix that post hoc. If original F chooses a diagnosis on S12, report the limitation and the stronger ambiguity-safe fixed checklist as above. Ensure no required evidence tool is hard-coded by reading labels at runtime; the planner is presented with tool menu only.

Behavioral controls beyond the 12 fixtures: deterministic tests for route label/order permutation (swap A/B and expected directional label), action-menu index remapping, missing/corrupt artifact, invalid indices, bool/string/float rejection, stale index, incomplete observation, unknown gate, repeated tool request, boundary cap, injected provider error, timeout and interrupted ledger. Do not consume extra live calls for these tests. An optional separate live paired order experiment may be designed for the final capstone, not automatically tonight.

## 5. Schedule, authorization, time and resource budget

### 5.1 Fixed schedule

Default: six repetitions of each of five real cases across four LLM arms = **120 real fresh trials**, in 30 case-repeat blocks. Per block worst-case A3+B3+C2+D2 = 10 attempted model invocations. Core cap **300**. The optional-but-recommended synthetic suite is one repetition of 12 fixtures across four arms = **48 synthetic fresh trials**, at most **120** calls. Two qualification probes = **422 total maximum attempts** for the full default schedule. The baseline uses zero LLM calls; one result per distinct case. A reduced schedule of three real repeats plus the synthetic suite has a 272-call ceiling including probes. Choose tier before any live calls and freeze it; no automatic expansion, retry, or change in sample size after looking at results. The standard default is 422 total attempts; only owner may authorize the budget explicitly. 422 is an upper bound, not a predicted actual count or a target to exhaust.

| Stage | Distinct cases | Repeats per case | LLM arms | Fresh trials | Max attempted calls |
|---|---:|---:|---:|---:|---:|
| Qualification | 2 harmless probe packets | 1 | — | 2 probes | 2 |
| Real core | 5 | 6 | 4 | 120 | 300 |
| Synthetic controls | 12 | 1 | 4 | 48 | 120 |
| Total | 17 research/control cases | — | — | 168 trials + 2 probes | 422 |

Default deterministic seed `29520261129`. For each repetition, use a reproducible seeded permutation of real case order and randomized four-arm order within each case block. Store explicit schedule rows and hash them before live execution; implementation must ensure each arm occurs exactly once per block. Do the same for synthetic fixtures. All real blocks precede synthetic blocks, preserving priority. For statistical interpretation, report repeated trials on the same case as repeated, not novel independent data. No adaptive case selection, no best-of-k, no cherry-picking. Keep all scheduled slots even if budget or time prevents execution.

### 5.2 Owner approval and bounded overnight execution

Use a single sequential model worker (no multi-client concurrency, no background GPU jobs, no uncontrolled loop). This is a deliberate design choice: previous single-worker CLI is proven and parallelism risks auth/usage-limit interference and time drift. CPU-only tests and exports. Use standard library Python, no package installation at runtime, no Docker requirement, no new subscriptions. Monitor only the approved campaign's PID, never kill other users' processes or interfere with current N25. No permission to spend an unbounded dollar amount. Owner explicitly authorizes max attempted calls and max elapsed hours. Default proposed limits: 422 calls total inclusive of qualification; 6 wall-clock hours; an optional reported-dollar guard of $10 (or lower owner cap). The previous tiny rich study cost about $0.011/call on average; costs vary. Do not promise a fixed bill; provider-side usage can be unknown, and a reported-dollar guard cannot guarantee an invoice cap. Missing cost triggers the budget policy below; never regard missing as zero. All probes count. Use the provider's existing authorized account; no new credential collection.

At launch create `authorization.json` with owner-confirmed call ceiling, max hours, chosen reported-cost stop threshold if any, approved source digest and policy version, timestamps, and initial cap. Before each new paired block require available worst-case model allowance for the entire block and enough wall time for a reasonable bounded attempt; before each call reserve a unique durable slot and check all limits. Hard deadline: do not start a call if its 195-second outer timeout plus a small cleanup margin extends beyond the deadline. Time includes qualification and elapsed wall clock across restarts, not just active work. Use monotonic time during a process and persisted UTC deadline across restarts. A deadline, global call cap or user stop leaves explicit NOT_RUN slots and still exports. Hard dollar guard: if cumulative reported cost reaches cap, stop before further calls; if a call reports no usage and owner selected a dollar guard, stop new calls and mark cost coverage incomplete (no estimating unreported costs as zero). An already in-flight call can cost money before reporting; disclose this limitation. No automatic daily rollover or new budget when resuming.

A normal invalid JSON, out-of-menu action, or unsupported action is a trial-level failure; seal it, fail closed, continue the balanced schedule. Distinguish true infrastructure blockers: authentication, model mismatch/unavailable, permission denial, incompatible CLI flags, hash/packet/reference tampering, exhausted provider usage, or storage failure -> stop fresh campaign immediately and export. Repeated transient transport errors (e.g. three consecutive provider errors/timeouts) -> stop, retain receipts. Do not automatically reattempt a failed trial or use an unguarded interface. A model-level failure does not automatically mean authentication or provider outage. No calls made solely to obtain a favorable result.

### 5.3 Checkpoint and interruption recovery

Use a new isolated owner-controlled root, never modify original `course-v21`:

```
$HOME/ME295/lab4-private/overnight-ablation-v1/<run_id>/
```

Implementation code lives in `$HOME/ME295/lab4-overnight-ablation-v1/` (NOT in original kit). Freeze code/source/adapter/registry/prompt hashes and schedule; copy only approved runtime projections into new run root if necessary, preferably use read-only verified source references. No reference in model cwd. Create an exclusive campaign lock; no double execution. Each slot has an immutable trial ID, directory, append-only hash-chained event ledger, and exclusive final/seal. Fsync a reservation *before* each attempted model subprocess; count reserved but uncertain calls against ceiling, even if interrupted. Record sanitized receipt after return, then validate before any tool; log exact chosen option, tool request, actual returned facts, hashes and timing. Capture signals at the controller level, stop starting new calls and preserve logs. On restart, require same lock and hashes, never rewrite sealed trial or retry an ambiguous/incomplete slot; classify incomplete, retain it, advance only after owner explicitly resumes and remaining cap/time permit. Do not silently clear a stale lock: verify PID identity (including start time where possible), refuse live lock, recover only dead verified campaign process or ask owner. No overwriting original paths; path-safe archive extraction; use resolved temporary roots to avoid macOS `/var` vs `/private/var` bug.

## 6. Exact implementation program contracts

Implement these programs in the separate extension. Python 3.9 compatible, stdlib, no network except the exact approved Claude subprocess in live mode. Import actual kit functions through verified paths; no copied substitute adapter. All program entrypoints validate arguments, return nonzero for blocked/corrupt states, and write machine-readable blocker information whenever output location is writable. Exit code alone does not establish scientific success. The controller calls these functions or scripts using argv lists, not shell interpolation. Do not hard-code fictitious results. Use `pathlib.Path.resolve()` and checked containment, exclusive create, bounded JSON reading, safe archive names. Default paths below are exact for the owner's machine; expose explicit path args for portability.

| Program (BUILD) | Required commands and responsibilities |
|---|---|
| `overnight.py` | `test`, `prepare`, `qualify`, `run`, `status`, `collect` (owner-facing one-command wrapper, preflight, locks, freeze, budgets, checkpointing, status, export). |
| `ablation_protocol.py` | Frozen schema, policies, seed/schedule, validated original inputs, new code hashes, artifact/manifest checks, packet validator, authorization and shared serialization utilities. |
| `build_controls.py` | Generate 12 synthetic fixtures and separately sealed private reference, no real source bytes or labels in runtime metadata; validate fixtures and reference bindings; deterministic reproducibility test. |
| `ablation_runner.py` | `execute_trial(...)`, original A packet, indexed B, hybrid C/D, baseline F, observed-only finalizer, model_turn integration, strict action-menu decoder, hash-chained trace, seal. No reference argument or import. |
| `verify_ablation.py` | Independent deterministic reconstruction of each trace using frozen input, packet, decision, menu, tool dispatch, receipts, authority, final status, budgets and seal; reject corruption. Separate checker for hybrid arithmetic (do not call production finalizer for the truth). |
| `score_ablation.py` | Read offline references only after sealed runtime output; compute endpoints and per-arm/per-case comparisons, statistical summaries, resource and failure tallies; missing slots and corrupt evidence not silently dropped. |
| `export_ablation.py` | Create privacy-reviewed numeric result archive, SHA-256 manifest, component demo, MAST candidates and concise Markdown summary; no original raw archives, private refs, credentials or raw provider logs. |
| `tests/test_*.py` | Offline unit, fixture, interruption, adversarial action-menu, budget and integrated replay tests; optional stub provider returns explicit fixture receipts labeled MOCK; never mix with fresh results. |
| `START_HERE.md`, `README.md`, `PROTOCOL.md`, `CHANGELOG.md`, `DATA_POLICY.md`, `READINESS.md` | Exact run instructions, preregistration-like rationale and endpoints, evidence scope, safety/permissions, model transport, original results preserved, known limitations, owner approval not assumed. |

### 6.1 On-disk schema

```
<run_id>/
  protocol.json                 # version, model/CLI, source, code, prompt, registry, schedule, refs digests; caps
  protocol.sha256
  schedule.csv                  # slot_id, cohort, case_id, group, repeat, block, arm, planned_order, max_calls
  authorization.json            # explicit owner allowance; no secrets
  qualification/                # separate harmless-probe receipts; reserved attempts
  runtime/                      # approved projected source manifests/artifacts or hashes to original read-only files
  offline_only/                 # owner-approved private reference bindings and synthetic answer key; not exported
  ledger.jsonl                  # global durable reservation/completion events
  trials/<slot_id>/
    steps.jsonl                 # canonical hash chain
    final.json                 # summary, actual decision, authority, reason, counters, gate, evidence IDs
    seal.json                   # SHA-256 of final and steps, protocol binding
  baseline/<cohort>/<case_id>/   # one deterministic run per distinct case
  snapshots/<timestamp>/       # non-overwriting offline reports and return archives
```

Use canonical UTF-8 JSON with sorted keys, no NaN or Infinity. Event fields: trial ID, seq, previous digest, event type, timestamp, protocol hash, model authority, prompt/packet hash, current menu or reproducible menu digest, remaining counters, reserved call ID, exact safe decoded decision/index if valid, rejection category, sanitized receipt, inspection target, observation/digest, reason, cumulative cap accounting. Store actual approved model packet locally or enough reproducible state to reconstruct it exactly; full private references and credentials are never model inputs. Final result references verified observation IDs, not unsupported rationale. For A/B, retain validated returned object or integer as appropriate; if invalid, keep fixed category/hash, not raw text. Evidence presentation to B/D must be reconstructable, including menu mapping per turn. Avoid trusting a final status written by the producer alone.

### 6.2 Exact CLI for newly implemented scripts

The user must be able to run the following without editing code or using placeholder paths. The development model is to implement these commands, not instruct the owner to run them before the implementation exists.

```zsh
export PATH="$HOME/.local/bin:$PATH"
cd "$HOME/ME295/lab4-overnight-ablation-v1"
python3 overnight.py test
python3 overnight.py prepare --profile full --seed 29520261129
python3 overnight.py qualify --allow-fresh --max-model-calls 2
python3 overnight.py run --allow-fresh --max-total-model-calls 422 --max-hours 6 --max-reported-usd 10
python3 overnight.py collect --reveal
```

`prepare` is entirely offline. It verifies original kit and rich inputs, freezes full schedule and proposed caps, runs fixed baselines, produces `PLAN.md` with exact slot/call counts and an approved numeric packet example, and prints the absolute run directory. It must not generate research model outputs. `--profile reduced` uses 3 real repeats + same 12 fixtures; cap 272. An explicit `--profile core` uses 6 real repeats only; cap 302. To avoid conflicting authorization semantics, qualification authorization reserves 2 calls under the campaign's cumulative ledger; `run` requires separate explicit approval of total ceiling including those 2 already attempted. `run` defaults to no inference without `--allow-fresh`, and refuses incompatible caps or missing qualification. `--max-hours 6` is maximum wall time from first authorized probe (including idle time before run), enforce UTC deadline. Dollar cap includes qualification reported usage. Do not ask for a token or key. `status` prints completed, failed, interrupted, remaining by cohort/arm, attempted/remaining calls and cost coverage, elapsed/deadline, lock status and latest return path. `collect` never makes model calls, always works on partial data unless integrity verification itself is blocked; even then provide a bounded failure report, do not fabricate metrics. Use unique timestamped snapshot and copy reviewed ZIP to Downloads using exclusive create; `--reveal` invokes `open -R` on actual file if macOS and otherwise prints path. If Finder fails, file remains and its absolute path is printed. `run --resume` explicitly resumes same frozen campaign, not a new authorization. Expose `--run-dir` for explicit selection; default if exactly one active compatible campaign, otherwise stop with paths rather than guessing. Do not overwrite or reuse an incompatible campaign. Use separate `--new-run` to start a different study only with new owner authorization; no automatic retries.

Provide `run_overnight.zsh` that is safe when user pastes a single command: verifies tests + prepare (or validated reuse), qualifies then runs if all checks pass, and always attempts collect on exit. It must not start live work without explicit owner flags. Owner-facing exact example after software is built:

```zsh
cd "$HOME/ME295/lab4-overnight-ablation-v1" &&
zsh run_overnight.zsh --profile full --allow-fresh --max-total-model-calls 422 --max-hours 6 --max-reported-usd 10
```

If helper handles qualification and run in one approved invocation, enforce same cumulative cap and wall time. Use `caffeinate -i` around only the local campaign on macOS, if available and owner wants overnight wakefulness; laptop must be plugged in, lid open, do not change system-wide sleep settings. Shell wrapper must preserve return code, collect even on a scientific/transport failure, and print final absolute archive path. No `nohup`, hidden remote process, or claim of background execution by ChatGPT. If user wants interruption, Ctrl-C stops their campaign, retains receipts; `python3 overnight.py collect --reveal` works afterwards. Use robust zsh quoting and no recursive restarts. If `prepare` encounters macOS temp alias, resolve directory roots and compare with checked parent containment; never disable path validation.


## 7. Independent evaluation, statistics, and required result artifacts

### 7.1 Scoring and denominator

Before the first research call, freeze the evaluation criteria in `protocol.json`: the reference target, required evidence IDs, permitted abstention semantics and case eligibility reside in a separately hashed private reference; the public protocol stores only its digest and schema. Preserve the original reviewed references for R01–R05, including each required-tool list. A score is earned only after the independent verifier checks the seal, event sequence, model receipt, decision/inspection linkage, source hashes, counters, observed evidence, authority and final disposition. The verifier must distinguish a valid fail-closed failure from a successful supported diagnosis. The scorer must recompute the target from the offline reference, not accept a producer-reported PASS. For an intentionally unresolved synthetic control, a planned evidence-backed abstention counts separately as a correct abstention; a transport error or invalid action cannot count as an appropriate abstention. If `F` or a hybrid finalizer disagrees with the independent oracle, retain the disagreement and mark it as an implementation/scientific failure rather than changing the oracle after looking at results.

Produce `TRIAL_RESULTS.csv` with every scheduled slot, including not-run slots. Required fields: slot ID, cohort, blinded case ID, group, block/repeat, arm, execution status, attempted indicator, independently verified indicator, final disposition, diagnosis (if any), correctness, required-evidence completeness, appropriate abstention, supported task success, valid decision count, attempted/reserved/unknown model calls, invalid JSON count, invalid menu count, tool inspections, wall seconds, reported input/output tokens, reported cost, cost coverage, failure category and evidence digest. Unknown measurements remain null; do not turn them into zeros. Separate `FIXED_BASELINES.csv` has one row per distinct case. The real reference answers and synthetic truth table are evaluated only offline; return only reviewed, approved derived outcomes and sanitized evidence excerpts.

Produce `POLICY_SUMMARY.csv` separately by cohort and arm, with planned/attempted/verified/successful/incorrect/abstained/failed/unrun counts; strict success fraction over scheduled slots; verified-trial success fraction and denominator; decision-format failures per attempted model call and per trial; evidence coverage; mean inspections/calls/latency/cost and cost-record count; per-case stratification. For observed binomial trial proportions give Wilson 95% intervals (n=0 => unavailable). Use the full scheduled denominator for the strict completion metric; label the interval descriptive, especially when early stops create nonrandom missingness. Do not present repeated trials on five fixed cases as independent industrial scenes. Zero observed failures is not proof of zero risk. For each real case report repeat count, successes, failure categories, interval, and all-repeat success indicator; do not equate an estimated p^k with observed pass^k. For each comparison report matched block/case wins/ties/losses, pairs with both results, and missing pairs. Use matched differences in strict supported success (B−A, D−C, C−A, D−B), plus D vs F. Summarize within case and average case-level differences (equal weight), as well as micro-average; no unjustified population p-values or significance claim from five related cases. Synthetic outcomes are stress-test evidence only. If intervals or bootstrap are computed, label their assumptions and unit of resampling; descriptive paired differences are sufficient. Report effect sizes, not only ranks. Include the interaction (D−C)−(B−A) descriptively. Distinguish equal *maximum inspection* budgets from intentionally reduced finalization calls in C/D; report actual costs and no counterfactual GPU savings as measured fact.

### 7.2 Evidence for the report and demonstration

Generate a self-contained local `REPORT.html` or `DEMO_EVIDENCE.html` with no external scripts/CDNs, and a concise `OVERNIGHT_SUMMARY.md`. Include frozen version/model/protocol hashes, actual schedule and completion, real and synthetic results in separate sections, success/invalid-decision/abstention rates, comparisons, resource coverage, representative trace sequences, systematic failure modes, limitations, and whether the evidence supports retaining LLM planning rather than a fixed checklist. Include actual component input/output examples: approved initial observation, menu, decoded model decision, tool request and returned evidence, feedback packet, deterministic finalization or model terminal decision, independent verification result. Distinguish authority and show failure examples as well as success. Select example traces deterministically by predeclared criteria (first verified real success per arm, first failure per category, first unresolved stress control), never fabricate or select only favorable examples. If no example exists say so. Export `MAST_CANDIDATES.csv` with actual trace references, observable shortcomings, candidate MAST labels only when supported, protection layer, and proposed corrective action. Distinguish infrastructure errors and ordinary task failures from MAST-coded failures. No claims of human review; original 20-trace sample stays separate. Record that the new ablation is post-Lab-4 exploratory work on known development cases, frozen before its own outputs. Report the original study independently even if follow-up improves results. Do not call the new system production-ready, or claim validated confidence, temporal accuracy, ILP results, or arbitrary-agent generalization.

### 7.3 Return package

`overnight.py collect --reveal` must write a fresh `ME295_Overnight_Return_<UTC timestamp>.zip` into Downloads, print its absolute path, SHA-256, bytes, planned/attempted/verified/success counts, and reveal via Finder if possible. Include `OVERNIGHT_SUMMARY.md`, `PLAN.md`, sanitized protocol and authorization metadata, `TRIAL_RESULTS.csv`, `FIXED_BASELINES.csv`, `POLICY_SUMMARY.csv`, `PAIRED_COMPARISONS.csv`, `FAILURES.csv`, `MAST_CANDIDATES.csv`, independent verification report, resource ledger summaries, approved example trace projections, local demo HTML, software test results, `READINESS.md`, limitations, and `SHA256SUMS.txt`. Check allowlist and privacy before zipping; no raw receipts containing provider bodies, secrets, original data archives, absolute paths, reference worksheet with personal identity, hidden Gold annotations or research images. Preserve full records locally. ZIP size target under 10 MB, maximum 30 MB; if too large split trace projections from summary in independent ZIPs with manifests, never truncate numerical denominators. Export a clear blocked/partial summary if no live calls are allowed or completed. Do not need the original Lab 4 return reuploaded with this ZIP.

## 8. Acceptance tests and launch gates

The implementation model must execute all new tests in an offline fixture mode first, and report actual pass/fail counts. At minimum test:

| Area | Required behavior |
|---|---|
| Original transport | Exact qualified file hashes, exact model and import; no new direct provider implementation; unchanged flags; parser accepts integer but rejects invalid JSON; no live calls in offline tests. |
| Object control | A packets and menus match the original rich runner for identical state/budget; same action semantics and stop conditions. |
| Encoding | Every legal menu integer round-trips to its exact decision; reject booleans, strings, floats, negatives, out-of-range indices, objects, unapproved actions and stale packet bindings; never coerce. |
| Hybrid | All 12 synthetic controls and five real artifacts exercise the independent finalization oracle with complete, partial and contradictory observations; no unobserved evidence is used; no model call after evidence sufficiency; explicit abstention respected. |
| Gate separation | A passing removal component cannot make blocked aggregate gate pass; ambiguous or missing receipts fail closed. |
| Source and privacy | Changed source/reference/lock/code hashes stop execution; invalid schema and extra fields rejected; no reference answer, owner identity or credential passed in packet; export allowlist enforced; resolve Mac temp aliases safely. |
| Baselines | Real checklist reproduces original 5/5 with ten inspections; synthetic stronger checklist evaluated without LLM; any divergence documented and blocks scientific claims until explained. |
| Budget | Exact full/reduced/core counts; no calls without approval; reserve before invocation; failed, timeout and uncertain calls counted; no wall-deadline extension on resume; cap including qualification; cost guard with missing usage; paired block admission; no unauthorized auto retry. |
| State recovery | Simulate interrupted call, malformed decision, repeated provider errors, tampering, lock contention and incomplete trial; preserve sealed receipts, continue model-level failures, stop infrastructure failures, export partial results, resume only explicit. |
| Verification/scoring | Independently reconstruct legal model→tool→feedback trajectories; reject fabricated tool evidence, changed counters, broken hashes, missing seals and final claims not supported by trace; all scheduled slots included; correct abstention not confused with technical failure; synthetic never pooled with real. |
| Statistics/export | Known Wilson intervals, missing denominators, paired comparisons, cost coverage, partial and complete ZIP checksums; verify no unsafe data in exported archive; open demo HTML locally. |

Preflight order: (1) validate Python 3.9 compatibility and frozen kit; (2) run existing kit tests plus new tests; (3) check authentic source/reference bindings and privacy scope; (4) freeze schedule and code; (5) compute baselines; (6) show exact caps and authorization; (7) qualify both response encodings with approved harmless calls; (8) run research only if all applicable gates pass. Any blocking test failure prevents fresh inference; fix in the new code and refreeze before first research output. After research starts, changes require a new named protocol, separate run and new approval. If time or authorization is insufficient, prioritize the real core and preserve an explicit partial result; do not change the frozen order or reduce the denominator after seeing outcomes. New study must not interfere with Helios or the existing course study. No additional model experiments are required for the original Lab Report 4; this is a supplemental study.

## 9. Developer handoff and delivery checklist

Deliver the complete new code directory as a ZIP named `ME295_Overnight_Ablation_Kit_v1_0.zip` with a single root folder `ME295_Overnight_Ablation_Kit_v1_0/`, source, tests, example synthetic fixture outputs clearly marked as fixtures, exact installation instructions, this spec, manifest and actual test log. Provide simple owner commands from Downloads to verify/extract and install into the separate code directory, without overwriting existing files. Include a one-command wrapper and a separate offline collect command. If implementation runs inside a development Claude session, do not let it initiate the authorized research campaign on behalf of the owner unless explicitly authorized; give the exact owner terminal command. Budget proposal is at most 422 cumulative attempted/reserved calls, six hours wall time and $10 reported cost; the owner explicitly sets the actual ceiling. This is not an estimate of completion time or a guarantee of cost. Lower approved budgets require the predeclared reduced/core profile before freeze. Ensure actual schedule and cap match profile. For every missing prerequisite, identify exact file/condition and supply a safe recovery step; no fake results or generic placeholders. Finish by giving actual implementation status, offline test counts, any known limitations, and where the reviewed return archive will be created.

### Owner's development-model instruction

Read this entire specification. Build the working overnight ablation package, not another plan. Use the existing authenticated Claude Code print-mode adapter and runner bytes exactly as specified in section 2. Do not attempt to fix the established interface by changing flags, auth, model, timeout, or SDK. Implement a separate bounded trial controller that accepts structured JSON objects and indexed JSON integers, with independent deterministic verification and scoring. Preserve all original Lab 4 outputs. Test locally without paid calls first. Deliver a ZIP with complete source and one simple owner-side launch command and a collect command. No live inference without the explicit budget approval in the run command. If something cannot be completed, provide the working subset and the specific blocker. The goal is a scientifically defensible architectural ablation, not a guaranteed favorable result.

# Optional fresh Claude investigation

The paper reports frozen historical experiments with model identifier `claude-opus-5-5` and Claude Code `2.1.332`. The offline reproduction uses their saved evidence and makes zero model calls. A fresh run is an additional experiment with its own dated records.

## Qualify your installed transport

The unchanged historical runner checks the exact original CLI binary hash. Mac and Linux installations may have different executable bytes even when they report the same version. The additive qualification script records the installed version and binary digest, then checks two harmless responses through the **same original guarded adapter**. One probe asks for a fixed JSON action object; the other asks for a fixed JSON integer.

This qualification retains the historical model ID, disabled built-in tools, empty MCP configuration, temporary working directory, one-turn provider limit, response-size checks, and exact returned-model-identity check. The domain inspections are performed by Python against the saved case records.

From `final_project/`, use the Claude account you have already configured locally:

```sh
claude --version
claude auth status
chmod +x reviewer_release/demo/vendor/engine/claude_adapter.py
python3 scripts/qualify_local_claude.py qualify --out ../me295-local-qualification --authorize-fresh
```

`qualify` authorizes at most two model calls. The output directory must be new. A successful run creates `../me295-local-qualification/qualification.json` with the observed version, model, executable digest, source digests, and successful probe results. A failed probe stops immediately and records its failure. The qualification file contains no account credentials.

## Execute one bounded investigation

```sh
python3 scripts/qualify_local_claude.py run --qualification ../me295-local-qualification/qualification.json --case R02 --policy C --out ../me295-fresh-investigation --authorize-fresh
```

This example asks Claude to choose at most two inspections for the middle-frame tracking question. Python then derives the answer from the collected observations. The command rechecks the installed version and binary digest against the qualification, durably reserves each model call before invoking it, and verifies the final trace with the retained independent replay implementation.

Policies `A` and `B` allow at most three model calls and two inspections. Policies `C` and `D` allow at most two calls and two inspections. `A`/`C` use named JSON actions; `B`/`D` use numbered choices. The five selectable cases and all tool inputs are the archived numerical fixtures described in the methods supplement.

Outputs include the authorization, each call reservation, ordered request/observation receipts, terminal record, and verification result. After replay verification, independent evaluation compares the final answer with the frozen reference and all case-required observations. Both transport status and scientific support are recorded. The fresh output stays outside the frozen research directory and is not included in any published paper denominator.

## Interpreting a qualification failure

- `AUTH_REQUIRED`: the local Claude account needs sign-in.
- `MODEL_UNAVAILABLE`: the account cannot access the exact archived model identifier.
- `CLI_ARGUMENT_REJECTED`: the installed CLI rejects a required historical guard.
- `PROBE_ANSWER_MISMATCH`, `DECISION_INVALID_JSON`, or `MODEL_IDENTITY_MISMATCH`: the guarded probe did not meet the recorded transport contract.
- `Transport changed since qualification`: the executable, version, adapter, or model identity differs from the saved qualification.

The script stops on these conditions. It does not substitute a different model or weaken the original guards. The offline reproduction and demonstration remain available independently of provider access. A different model or adapter requires an explicitly documented new protocol and new evaluation.

## Verification in this release

The qualification wrapper is tested with controlled local responses for the authorization gate, first-probe failure, changed-transport rejection, and bounded successful execution. Provider qualification was **not run** while preparing this package; no fresh experimental results were generated.

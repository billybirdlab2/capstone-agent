# ME295 overnight ablation kit v1.0

Use **START_HERE.md** for installation, live smoke, unattended continuation, recovery and the morning upload. The package uses Python 3.9 or later and the standard library. The host paths in the frozen rich lock must match the owner Mac. No private source datasets or user login are distributed.

## Implementation

| Program | Function |
|---|---|
| overnight.py, run_overnight.zsh | Owner-facing commands, test and delivery gates, reuse and resume, process-scoped sleep prevention, final collection |
| campaign.py | Process lock, UTC and monotonic deadline, caps and durable reservations, preflight, probes and pilot |
| ablation_protocol.py, plan.py | Pinned course dependencies, approved source/registry/answer bindings, deterministic schedule and protocol |
| build_controls.py | Artificial observations, independent truth table, case blinding |
| ablation_runner.py, policy.py | Four policies, evidence-gated finalization and strong fixed comparator, original model transport |
| verify_ablation.py | Offline per-slot seal, transition, independent arithmetic and receipt checks |
| score_ablation.py, export_ablation.py, reporting.py | Independent reference joins, trial and policy tables, comparisons, HTML and allowlisted export |
| tests | Offline regression suite including isolated fake CLI subprocesses |

All live entry points require explicit approval and use the original v1.2 `runner.model_turn` and `claude_adapter.py`. The release manifest pins executable files. The study protocol additionally binds programs, cases, prompts, schedule and the reviewed reference. Each live qualification binds the installed Claude executable, version, model and probe instructions. No model is invoked on import or collection.

## Schedule and accounting

| Profile | Archived trials | Synthetic trials | Maximum calls including both probes |
|---|---:|---:|---:|
| full | 120 | 48 | 422 |
| reduced | 60 | 48 | 272 |
| core | 120 | 0 | 302 |

Default seed 29520261129 randomizes case and arm order within the prespecified blocks. Five real cases are archived measurements. Twelve synthetic controls exercise complementary and ambiguous evidence. Each fixed baseline runs once per distinct case. A and B permit three model decisions, C and D permit two, and all arms permit two evidence inspections. Trial failures are retained. The controller admits new matched blocks when the remaining call allowance covers the worst case for that block.

The study root is `~/ME295/lab4-private/overnight-ablation-v1/`. Code installation is `~/ME295/lab4-overnight-ablation-v1_1/`. An advisory kernel file lock releases on process death, so no lock-file deletion is needed. A reservation is durable before the provider subprocess begins. The controller preserves incomplete slots as interrupted. The ledger, seals and independent checks detect accidental changes. These files are owned by the user and are not an externally signed record.

See **PROTOCOL.md** for the full original implementation specification, **READINESS.md** for verification and limits, and **DATA_POLICY.md** for the disclosure boundary. Run `python3 overnight.py --help` for commands.

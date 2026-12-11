# The next research study

The completed project tested source selection and record inspection on development data. The next primary question is whether Claude can gather the records needed for a complete answer on **unfamiliar worker–vehicle tracking failures**, compared with a frozen conditional Python policy. This is a proposed protocol; this release reports no held-out results.

## Primary paired comparison

Hold out entire, authorized recording sessions so adjacent frames from an encounter remain in one split. Before running either investigator, an independent reviewer records the reference answer, acceptable deferrals, and minimum supporting observations for each selected gap. Candidate gaps should include detector misses, missing masks, dropped exported masks, frame/time misalignment, and insufficient records, as supported by the newly collected data.

Freeze the model ID, prompt, menu, fixed conditional rule, two-inspection allowance, retry behavior, and stopping conditions. Give Claude and the script the same initial summaries and access to the same records. Both use the same deterministic final checker so the principal comparison isolates selection of evidence. A separate paired experiment can compare finalizers on identical collected observations.

The primary endpoint is the proportion of questions answered correctly with every required record, including predeclared appropriate deferrals. Analyze paired differences by independent capture session. Repeated runs within one session describe variation on shared evidence. Record protocol rejection, missing evidence, wrong answers, model calls, inspections, latency, and complete available usage separately.

## Connecting evidence quality to the safety goal

As a distinct downstream measurement, reviewers mark worker–vehicle **shared-zone crossing intervals** in held-out videos and identify the timestamps that can be established from observed positions. Preserve missing positions as gaps. Annotate object identity, image location, visibility, and timing; introduce camera calibration or an independently measured coordinate transform before reporting physical distances or speeds.

Compare how much independently supported trajectory evidence each investigation policy supplies and how often it enables a correct crossing-interval judgment. A later candidate rule would specify an observable condition, its supporting timestamped examples, and counterexamples for expert review. The investigation endpoint and downstream event endpoint receive separate scores.

## Measurement and provenance

| Measure | Reference and interpretation |
|---|---|
| Complete investigation | Correct frozen answer or justified deferral plus every required observation |
| Grounding coverage | One-to-one IoU ≥ 0.50 matches to reviewed object instances, with class agreement reported separately |
| Detection precision | Use only cases with a complete annotated inventory and inspect unmatched proposals |
| Trajectory availability | Timestamps with independently verified object positions and separately counted gaps |
| Shared-zone crossing | Reviewer-established event interval and agreement within a predeclared time tolerance |
| Resource cost | Calls, actual inspections, latency, and provider usage for every attempted run, including failures |
| Failure attribution | Access-controlled original response and adapter diagnostics, with redacted release material |

Store the sampling rule, independent session count, reference hashes, policies, and endpoints before evaluating outputs. Retain rights-controlled footage and raw model responses in the authorized research environment. Release permitted numerical records, selected redacted traces, and scripts so each reported result has an auditable source.

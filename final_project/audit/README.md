# Human review of 20 recorded attempts

On December 8, 2026, the reviewer considered every attempt in a sample frozen before the repeated-run stage. The records cover five cases. Five attempts had a specific failure, twelve showed no specific audited failure in the excerpt, and three remained inconclusive. Records S009, S013 and S017 each document a permitted removal-check selection while the overall restart gate remained blocked. The observation does not establish a false overall pass or downstream misuse.

MAST stands for Multi-Agent System Failure Taxonomy. This study adapted the taxonomy to a single model interacting with domain tools. Severity describes the consequence; occurrence reflects the number among the 17 conclusive records; detectability describes how the failure could be caught. Here the row labels below reflect the final human-reviewed export.

| Code and count | What the evidence supports | Severity / occurrence / detectability | Protection |
|---|---|---|---|
| 3.2, incomplete verification, four attempts on one scene | The selected route's four proposals had zero location or category matches among four reviewed objects. The action was permitted. The partial inventory cannot classify all proposals as false positives. | 3 / 3 / 2, occurrence 4/17 | The controller should require independent spatial support before accepting a selection as research evidence or defer for review. |
| Provisional 1.1, one response-parsing failure | The first action response was rejected; no alternative inspection executed. The system safely requested human review. Raw response text is unavailable. | 2 / 1 / 1, occurrence 1/17 | The controller should validate the response against its current menu, log the specific rejection and retain a privacy-appropriate failure receipt. |

## Rating scale used for this project

MAST names the failure class. The following ordinal ratings are the project's severity, occurrence, and detectability convention; they are separate from the taxonomy code.

| Rating | Severity: consequence | Detectability: how the failure is caught |
|---|---|---|
| 1 | Minor inefficiency | Automated validator catches it |
| 2 | Investigation interrupted or rework required | Independent score detects it |
| 3 | Unsupported evidence may affect research | Manual examination needed |
| 4 | Potentially consequential accepted result | Difficult to detect |

Occurrence uses the **17 conclusive reviews** as its denominator. For a mode with `n` affected reviews, apply these rules in order: rating 1 when `n = 1` or `n/17 ≤ 5%`; rating 2 when `n/17 ≤ 20%`; rating 3 when `n/17 ≤ 50%`; otherwise rating 4. Thus the four repeated verification failures have occurrence 3 (4/17), and the single parsing interruption has occurrence 1 (1/17). The one-event rule makes that singleton rating explicit.

The final tuples are **3/3/2** for incomplete verification and **2/1/1** for the provisional response-parsing classification. They summarize the reviewed sample and proposed protection priorities. Repeats from one scene share the same underlying evidence.

For the first grounding failure, the reviewer also proposed improving annotation coverage and aligning category names across methods, then requiring independent spatial and categorical support. These are candidate improvements. The record establishes a zero-match selection and does not diagnose the reason for it. The public CSV preserves the reviewer’s proposed fix on each applicable record.

Use [the final rows](MAST_AUDIT_PUBLIC.csv) for the recorded dispositions, evidence and step references. The [public summary](MAST_AUDIT_PUBLIC_SUMMARY.json) gives the denominators. The raw pre-review worksheet in the [archived evidence directory](../reviewer_release/evidence/audit/MAST_AUDIT.csv) and the AI-proposed classifications in the historical extensions folder are earlier inputs to the review. Their pending fields and earlier ratings do not describe the completed assessment.

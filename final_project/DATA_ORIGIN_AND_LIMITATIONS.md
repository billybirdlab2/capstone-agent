# Data origin, scope and permissions

William Welch's prior industrial-video research supplied the development examples and tracker diagnostics. The reference source revision is `0cf8503bbb7ae8d95555233dffe2b6d17f3ea471`. File-level provenance includes upstream archive hashes, the eight original vendored source checks, the five historical tracking-fixture hashes, public excerpt digests, and the tests for reconstructing diagnostic requests. [Historical source inventory](reviewer_release/SOURCE_INVENTORY.md) · [Source verification receipt](reviewer_release/validation/SOURCE_VERIFICATION.json)

| Evidence | What a reviewer can reproduce | Limit |
|---|---|---|
| Grounding | Join 14 paired development frames and archived match counts; run the original one-to-one scorer on a synthetic boundary example. | Labels cover part of each image. Raw historical coordinates and unlabelled-object ground truth are unavailable. Historical counts cannot establish precision or exhaustiveness. |
| Tracking | Re-dispatch numeric inspections, inspect registration and visibility separately, regenerate deterministic outcomes on the five historical questions. | Positive visible counts alone establish neither physical identity nor true motion. |
| Model behavior | Review selected decisions, allowed choices, feedback, digests and failure labels; re-execute 14 diagnostic traces with recorded decisions and validate 168 trial rows. | Private provider envelopes are unavailable. The rejected response in the human sample cannot be assigned uniquely to the model or its adapter. Original private full-chain validation is represented by its dated receipt. |
| Human review | Join the predeclared 20 traces to public dispositions and ratings, including three inconclusive cases. | Only 17 were conclusive. Multiple attempts share cases. The signed worksheet and free-form personal notes stay private. |
| Additional challenge | Run four designed cases with the same observable symptom and differing diagnostic mechanisms. | The adaptive rule was developed after seeing the cases. Neither unfamiliar real cases nor prospective model performance have been measured here. |

The public edition contains project code, chosen numeric source records and traces, designed fixtures, tests, the paper, and a numeric-only interactive viewer. The source hashes identify upstream files without distributing them. Historical lecture/template materials, presentations, recorded video, Google Slides share links, student worksheets, raw media, masks and full provider transcripts are excluded. The two historical inventory files describe an earlier, larger package.

Only the curated research directory is included in the publication workflow. Course handouts and private source media remain in the private submission kit. The public preflight checks expected file types and common credential signatures via `python3 scripts/preflight_publication.py`.

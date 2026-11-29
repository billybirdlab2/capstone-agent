# Reviewing the sampled traces

Open LOCAL_TRACE_VIEWER.html in your browser. Copy MAST_REVIEW_WORKSHEET.csv to MAST_REVIEW_COMPLETED.csv. Edit only the columns starting with review_status that describe your review. Preserve trace_outcome, technical_status, scientific_status and every original sample/digest. Only fill in what you checked. The final export validates and retains your review.

* Leave MISSING unchanged when the original sample has no sealed trace. Leave PENDING if unread, or choose UNVERIFIED for insufficient evidence. An incomplete audit can still be returned.
* For an inspected trace with no observed failure, enter NO_OBSERVED_FAILURE under review_status, your reviewer name or approved alias, review_date as YYYY-MM-DD, a concrete observed_evidence statement, and step_reference such as “steps 1–3”. Leave all failure fields blank.
* For an evidenced error, choose FAILURE. Use INFRASTRUCTURE if the receipt identifies transport or provider failure. Enter a unique failure_event_id (for example E1), failure_family, observed_evidence, step_reference, proposed_fix, reviewer and date. Add an appropriate course mast_code only for an observed MAST failure. The exporter fills the corresponding mast_label. Leave MAST code and label empty for infrastructure. For multiple failure events, copy that sample row and use E2, E3, etc. A repeated case is not automatically a failure. The viewer deliberately omits raw media, filesystem paths and provider output.
* Severity uses 1 minor inefficiency, 2 rework, 3 wrong research claim or 4 serious safety implication. Detectability uses 1 immediate deterministic, 2 offline/trace, 3 human or 4 currently undetectable. Enter N/A if unknown. Enter environment, harness, repository, prompt, external/infrastructure or N/A for protection_layer. In notes distinguish actual catcher from proposed catcher. Do not include personal names of workers, private paths, credentials, URLs or raw reference data in narrative.
* The export computes occurrence from distinct reviewed traces with that MAST code (or family if uncoded), over all reviewed traces. Rating 1 is one trace or up to 5%, 2 is over 5% to 20%, 3 is over 20% to 50%, and 4 is over 50%. Numbers describe this audited sample only. A trace may contain multiple events.

| Code | MAST label |
|---|---|
|1.1|Disobey task specification|
|1.2|Disobey role specification|
|1.3|Step repetition|
|1.4|Loss of conversation history|
|1.5|Unaware of termination conditions|
|2.1|Conversation reset|
|2.2|Fail to ask for clarification|
|2.3|Task derailment|
|2.4|Information withholding|
|2.5|Ignored other agent's input (adapted to tool feedback in this single-agent study)|
|2.6|Reasoning–action mismatch|
|3.1|Premature termination|
|3.2|No or incomplete verification|
|3.3|Incorrect verification|

# Review the candidate and finish the class templates

The top-level `lab4.py collect` command (see START_HERE.md) generates a local candidate while it builds the data handoff. A candidate can show NOT_READY and still contain the research tables needed for the report. Open its `Lab_Report_4_Welch_Candidate.html`, `Lab4_demo_slides_Candidate.html`, `DEMO_EVIDENCE.html`, `RESULT_FIGURE.html` and `FINAL_SUBMISSION_CHECKLIST.md`. Where a compatible Office library is already installed, the builder also writes editable DOCX and PPTX. It uses an existing LibreOffice renderer when available. Without Office rendering software, the standard-library renderer writes a printable report PDF and demo PDF directly. Both use the same measured content as the editable HTML. Open and check every page. The generated content, computed tables and local ZIP can be used without installing anything.

## What needs human judgment

1. Download both official templates and the current CodeGrade instructions. Work in private copies. Complete the course fields in their original layout, match the measured results with the exact case-policy tables, and verify the contents of the rendered files. If the course requests different formats, follow the actual instructions. The builder’s optional promotion workflow specifically supports PDF/DOCX report and PPTX slides.
2. In the same case trace, show the actual input, model decision, tool result, updated observation, next model decision and independent outcome. Present the actual escalation if it stops. Use C01 SAM and C09 qualification receipts to distinguish a weak scientific result from a technically contained failure or an unresolved gate. If the fresh sequence is unavailable, document that milestone as incomplete.
3. Run the owner checks in the top-level guide. Write a dated personal note stating which C01/C03/C09 records were inspected, any discrepancies and whether you actually inspected raw visual evidence. Finish the MAST worksheet in MAST_REVIEW.md. Cases without semantic labels remain unreviewed.
4. Confirm AI use, resource counts and disclosures, local/remote code revision, instructor access, and any course-specific submission requirements. The actual course portal controls delivery and due time.

## Optional signed candidate

Use this only after you have actual template-migrated files and have checked their content. The unsigned form sets all checks to false. No script assigns a human signature. In Terminal, use paths to the same study and collected snapshot as printed by the top-level launcher. The following block prompts for the needed directories and files so it also works when the study has a custom location.

```zsh
cd "$HOME/Downloads/ME295_Lab4_Course_Kit_v2_1" || return
read "WORK?Frozen study directory: "
read "TABLES?Verified tables directory from the collection snapshot: "
read "AUDIT?Audit analysis directory: "
read "BEH?Behavioral results directory: "
read "AUDITZIP?Reviewed or provisional audit ZIP file: "
read "TMPL?Folder containing the two downloaded templates: "
read "WRITTEN?Exact written template filename within that folder: "
read "DEMO?Exact demo template filename within that folder: "
read "FORMATTED?Folder of checked, formatted final documents: "
REVIEW="$HOME/ME295/lab4-owner-review-$(date +%Y%m%d-%H%M%S).json"
python3 extension/build_submission.py review-form --work "$WORK" \
  --report-template "$TMPL/$WRITTEN" --demo-template "$TMPL/$DEMO" \
  --formatted "$FORMATTED" --out "$REVIEW" &&
open -e "$REVIEW"
```

The three recognized files in FORMATTED are `Lab_Report_4_Welch_FINAL.pdf`, `Lab_Report_4_Welch_FINAL.docx` and `Lab4_demo_slides_FINAL.pptx`. Review the author, comments, document metadata, private links and imagery before approving them. The form binds each byte sequence and both original templates by SHA-256. Type your own name, actual review date in YYYY-MM-DD form, current HTTPS GitHub repository URL and verified full 40-character code/evidence commit. Set an item to true only for a check you performed. Save and close the form. The structured form records the sign-off; keep detailed source review notes privately and include approved findings separately in the written report.

```zsh
DEST="$HOME/ME295/Lab4_Candidate_$(date +%Y%m%d-%H%M%S)"
python3 extension/build_submission.py build \
  --kit "$PWD/ME295_Lab4_Execution_Kit_v1_2" --work "$WORK" \
  --tables "$TABLES" --audit "$AUDIT" --behavioral "$BEH" \
  --audit-return "$AUDITZIP" --templates "$TMPL" --formatted "$FORMATTED" \
  --owner-review "$REVIEW" --out "$DEST" &&
python3 extension/build_submission.py check --submission "$DEST" &&
python3 extension/build_submission.py package --submission "$DEST" --out "$DEST.zip"
```

Add `--rich-results` with the scored rich directory or `--n25-status` with the authorized current receipt on the build command when available. The formatter marks completeness only when the submission is tied to the actual study, templates, approved documents and human checks. A paired tie or loss is a legitimate result. Full audit breadth and richer case breadth are reported separately. If the check succeeds but the verdict reads NOT_READY, inspect FINAL_EVIDENCE_AUDIT.md. The package command verifies integrity even for an incomplete candidate and leaves the verdict intact. Review the ZIP locally before any intended transfer. No publication, git push or CodeGrade submission runs automatically.

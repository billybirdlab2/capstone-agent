# Demonstrate the research in three minutes

Open `reviewer_release/index.html` in a browser. Everything shown below uses recorded decisions and numeric measurements. The buttons that run a deterministic check execute local JavaScript. They make no AI calls.

The research question is whether Claude helps a researcher select useful location evidence and complete a tracking investigation. The opening example and tracking example come from separate recorded experiments.

## 1. An alternative produces a useful location — about 45 seconds

Choose **Find objects**. The default record is **One image with no original detections**. Use **Next step** to follow the sequence.

Say: “In this particular image, the original detector proposed zero object boxes. Claude requested a saved Grounding DINO plus SAM2 result. That method had four candidate boxes. Claude selected the whole set, and independent review found one location-and-category match among 19 reviewed objects.”

The example demonstrates the inspection–observation–decision loop. The separate 14-frame comparison below measures policy performance: original 32 reviewed-location matches, feedback Claude 33, and the conditional Python rule 36, from the same 205 reviewed object instances.

## 2. An ID persists while its measured position disappears — about 45 seconds

Choose **Investigate tracking**. Leave **Does a registered ID still have a visible middle-frame location?** selected. Read the three-frame table, then click **Run the deterministic check**.

Say: “Both saved tracker configurations retained one registered identity in the middle frame, but neither produced a visible mask. The ID is a bookkeeping link. The mask supplies observed pixels. This frame contributes a gap in the measured trajectory.”

Under **How Claude investigated**, advance through the two continuity inspections and the final answer. This is one recorded example of a complete evidence-backed investigation.

## 3. A correct label still needs the required records — about 45 seconds

Choose **Compare designs**, then select **Correct restart answer with a required check missing**. Advance to **Independent evaluation**.

Say: “This attempt returned the correct blocked-restart label. It inspected restart and probe records, but it omitted the removal record required to establish which qualification check was responsible. The evaluator therefore rejected the answer as incomplete. Correct wording and a completed investigation are separate outcomes.”

The nearby matrix compares the four whole workflows. Both allow two inspections; Claude-finalized workflows allow three model calls and Python-finalized workflows two. Explain the 26/60 versus 4/60 historical results using those configuration differences.

## 4. End with the reliability finding — about 30 seconds

Choose **Results & reliability → Repeated runs & human audit**.

Say: “The separate human audit reviewed 20 preselected attempts. Four failures repeated one scene where the selected boxes matched none of its four reviewed objects. One response could not be parsed; its origin remains unresolved. Three records lacked enough downstream evidence for a conclusion. The main lesson is to let an investigator request evidence while independent checks determine which results can be used.”

## Command-line alternative

Run these from the `final_project/` repository directory:

```sh
bash reproduce.sh
python3 reviewer_release/demo/demo.py execute --trace R02/iterative
python3 reviewer_release/demo/demo.py execute --trace T0001
python3 reviewer_release/demo/demo.py check --case S08 --policy checklist
```

The first diagnostic trace is supported with no missing required inspection. The second is unsupported with `inspect_removal` missing. The designed control has two failing qualification components and returns human review because those measurements do not isolate a single explanation.

The viewer retains technical record identifiers in source details so each explanation can be traced to the exact archived record. The spoken presentation can use the descriptive titles above.

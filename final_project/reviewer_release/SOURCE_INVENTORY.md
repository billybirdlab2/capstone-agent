# Source inventory and verification scope

The historical reference is Git commit `0cf8503bbb7ae8d95555233dffe2b6d17f3ea471` on `lab4-iterative-grounding`. Its branch head was retrieved and checked against the submitted report. The earlier course-review edition was prepared on the local branch `demo/reviewer-release-v1`. The historical manifests preserve that edition’s inventory; the current public files and completed review are listed in the parent directory.

## Source records

The following are original input files identified by basename. Restricted archives and the university course materials stay outside the release. [Machine-readable source sizes, full SHA-256 digests and code origins](validation/SOURCE_VERIFICATION.json).

| Original source | Use | SHA-256 |
|---|---|---|
| `ME295_Lab4_Final_Report_and_Demo.zip` | Curated report/deck materials, results and sanitized excerpts | `db9e1c22c4731a2f4ce621ccb1cb9a72aef574cb4a69fa0f09d6146f7bd14e98` |
| `ME295_Lab4_Return_20261129T064945930895Z.zip` | Source course return and nested audit return | `e57d7b5a84338cd88bb7432f1992456746e7109260324988498d5f89f7cd4c09` |
| `ME295_Overnight_Return_20261129T080416720358Z.zip` | Source architecture results, protocol and original verification receipt | `a1f8eb3f2e2fc2e35cad57e0921e3b2e7ad3535ec0d9b777cab85e9c9e855594` |
| `ME295_Lab4_Course_Kit_v2_1.zip` | Archived tracking tool registry, case builder and scoring code | `94b2c7b5d060c014755e746b56eb801bd7f50b8820b10762fd867a5370bbfb53` |
| `ME295_Lab4_Execution_Kit_v1_2.zip` | Qualified v1.2 runner, Claude adapter and box scorer | `15c272f29ae240ff464aabafd4b26f11995541df59e8d1958b795393a63f06cd` |
| `ME295_Overnight_Ablation_Kit_v1_1.zip` | Configuration A–D policies, original numerical checker and synthetic fixture builder | `eeb6b2e824cd56a5a5274c09605c76b288d17728cf1912900e23dd10034e908b` |
| `N25_Repaired_Full_Run_v1_12.zip` | Historical v1.11 qualification, removal and restart receipts | `7004af816b8a0bf3fd93f1151bf6b5b4c9e45928397fd316bed4e342b57df1f6` |
| `N25_DIAGNOSTICS(5).zip` | Historical v1.8 numerical tracking, frame identifiers and technical smoke receipts | `73f7e0bce9b7cc99f0fa0ddeb3f3fd295589162ac654846d35a103fd10a246f3` |
| `Lab_Report_4_Template-20261129T175251Z-1-001.zip` | Official template for component-level slide requirements | `a279bdfdbe3f32184f9cf10e18be824f4548094f991e840ebe3ccb0954e911cb` |
| `Lecture 16.pdf` | Reliability criteria, human audit and eight readiness items | `cd4e7996604edecb8d01c3aab0e6d29b7b1caed7b3c8a50b1cc1bf6cd47d68b0` |
| `Lab-Guideline.docx` | Integrated Lab 4 workflow, repository and reporting requirements | `e5264a645248c9119b9aee7fb1d21cc4ab76d5a87806086a8ee1e30b4d7555cb` |
| `Project-Guideline.docx` | Final project expectations and separate paper/repository/presentation requirements | `f678ccaca57d3ff3733fa923860642a938d302873abe2cda8eb6ad15e119b64c` |
| `Pasted text(20261129-050310).txt` | Captured course announcement with slide cutoff | `100d323b486b50171eccfda7647bc767db2fe7bbadb781d29d4ae6976f2154cb` |
| `Lab_Report_4_Welch_FINAL.pdf` | Final submitted report with Google Slides and Git revision links | `d7a06a852c7f016deca17dc90154ba6b9017b30ff4fab674f38d3e6811b66a1c` |
| `ME295_Demo_Implementation_Spec_v1_0.md` | Requested implementation and acceptance criteria | `a6ef349c831822b1f46768368695d3bfcb2fb5ac1645b751c9d90b0073b4a140` |

## How each example was recovered

| Example | Source in the release | Verification |
|---|---|---|
| C03, Claude with feedback | `evidence/primary/traces/smoke_C03_iterative.json` and independent `results_by_case.csv` smoke row | Authenticate source file, check original event order, observed route, selected candidate count and joined match counts. The fourteen-frame totals exclude the smoke run. |
| C03, conditional comparison | `evidence/primary/traces/fixed_C03_conditional.json` | The deterministic conditional rule inspects the detector-and-refinement route because the original count is zero. |
| C01, four proposals with zero reviewed matches | `evidence/audit/excerpts/S001.json`, original-run row in `evidence/audit/TRACE_INDEX.csv` | Excerpt S001 and the C01 replay entry reference the same investigation. The evaluator uses its own denominator of four reviewed objects. |
| C03, invalid JSON | `evidence/audit/excerpts/S002.json` and `evidence/primary/FAILED_MODEL_TURNS.json` | Run 2 of the reliability schedule, the first repeat on C03. Only the failure category and receipt were released. |
| C09, removal receipt and blocked gate | `evidence/primary/traces/diagnose_C09_iterative.json` | Check the selected removal receipt at component scope. It cannot override the blocked overall gate. |
| R01–R05, measured inputs | `demo/fixtures/tracking/`, `evidence/rich/RICH_PER_CASE.csv` | Source case builder at the recorded Git revision regenerated all five files from two original N25 archives. Every resulting SHA-256 matched the historical artifact. |
| R01, R02 and R03 investigation events | `evidence/rich/RICH_TRACE_EXCERPTS.json`: qualification, technical_window and saved_window respectively | Recompute available numeric tool responses from the authenticated fixtures. Missing prompt text and provider strings remain unavailable. The two later iterative investigations were unrun. |
| T0008, T0005, T0001 and eight additional design examples | `evidence/overnight/TRACE_EXAMPLES.json` and trial rows in `TRIAL_RESULTS.csv` | Match policy, task, authority, required observations and outcome. The original verifier’s coverage is retained in `VERIFICATION.json`. |
| All 12 designed controls | `demo/vendor/build_controls.py`, `evidence/overnight/FIXED_BASELINES.csv` | Regenerate the original seeded fixtures. Python runs and verifies the original fixed policy. Browser parity tests exercise the same inputs and boundary conditions. |
| Human failure review | `evidence/audit/MAST_SAMPLE.csv`, `MAST_AUDIT.csv` and sample excerpts | The frozen sample and unsigned worksheet preserve the pre-review state. The [completed human assessment](../audit/README.md) gives the disposition and ratings for all 20 attempts. |

A full file map for the runnable examples is in [evidence_index.json](evidence_index.json). The browser data are a derived, versioned projection built by [export_evidence.py](demo/export_evidence.py). Its source and released-trace hashes identify different byte sequences. Full private provider chains were outside this export. The archived original verification receipt is evidence of the original check. The new validator checks the released event transitions and numeric bindings independently.

## Optional recovery from the original tracking archives

Owners who hold both archives and a checkout at the recorded revision can reproduce the five numeric files. With the archives and the repository checkout as siblings of the extracted demo, run the following from the demo folder. The output directory must be new.

```sh
python3 recover_tracking.py --repo ../capstone-agent --qualification ../N25_Repaired_Full_Run_v1_12.zip --diagnostics '../N25_DIAGNOSTICS(5).zip' --out ../recovered-tracking
```

The reader hashes both archives, validates the checked-out source revision and the five output file digests, and only then installs the numerical projections. No media are copied. The supplied fixtures already allow the reviewer to reproduce the checks offline.

Historical image-level geometry, raw private provider text and an independently adjudicated unseen challenge remain unavailable. The signed human review is private. Its identity-reduced dispositions and reviewed evidence references are included in this edition. The box scorer has a synthetic executable example. The source hashes and raw-media permissions stay under the owner’s control.

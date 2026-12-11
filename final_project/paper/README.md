# Toward Automated Safety Rules from Industrial Video: Evaluating Claude for Evidence Investigation

William Welch · AM/ME/CE 295 · December 2026

[Read the submission PDF](William_Welch_ME295_Final_Paper.pdf) · [Editable LaTeX source](William_Welch_ME295_Final_Paper.tex) · [Detailed methods and results](METHODS_AND_RESULTS.md)

The PDF contains four IEEE research pages, including references, followed by a one-page AI Use Declaration. The methods supplement documents the experimental populations, precise policies, scoring rules, numerical results, resource accounting, and source records.

## Research question and narrative

Studying worker–vehicle interactions requires locations and evidence that those locations persist through time. Earlier video experiments produced missing detections and retained object IDs with missing intermediate masks. Those observations motivated two separate archived investigations: selecting a useful detection source for an image, and inspecting tracker records to explain a gap or a blocked acceptance check.

Claude receives a bounded set of read-only actions. It can inspect another recorded observation and then select a source, answer the question, or request human review. Independent evaluation measures reviewed-object coverage for source selection, and checks both the answer and the required inspection history for tracking investigations.

## What the experiments establish

Feedback-guided Claude covered 33 of 205 reviewed object instances across 14 development frames; the original source covered 32 and the conditional Python rule covered 36. The gain occurred on one image. The low absolute coverage makes missing locations the main obstacle to later trajectory analysis.

Across repeated historical tracking questions, Python-finalized workflows completed 26 of 60 investigations with the correct answer and required records, compared with four of 60 for Claude-finalized workflows. Interface, stopping behavior, and model-call allowances also varied, so this comparison evaluates the complete configurations. Invalid formats, unavailable actions, and incomplete inspection histories explain different ways a plausible investigation can fail to produce usable evidence.

The separate human audit reviewed 20 selected attempts. It found four repeated unsupported box selections in one scene, one parsing interruption, 12 records without a specific audited failure, and three inconclusive records. The MAST guide preserves failure codes, rating scales, evidence, and protection layers.

Together, the studies show occasional useful model-directed inspections and strong explicit rules on the known cases. The next experiment compares Claude and conditional scripts on unfamiliar recordings under matched budgets, with complete evidence-backed investigations as the primary endpoint.

## Reproduce the reported results

From the repository root:

```sh
bash reproduce.sh
```

This checks numerical summaries, retained decisions, fixed policies, selected trace transitions, and software behavior without new model calls. Full original perception inference and historical geometric rescoring require the private source data. See [reproduction instructions](../REPRODUCE.md), [data provenance and scope](../DATA_ORIGIN_AND_LIMITATIONS.md), and [result calculations](../analysis/README.md).

## Rebuild the PDF

The delivered PDF is already compiled. The source uses the standard IEEEtran conference layout and contains its figure and references directly. A TeX installation must provide IEEEtran and the packages named at the beginning of the source. This edition was compiled with pdfLaTeX and the IEEEtran conference class.

From the repository root, with Tectonic installed:

```sh
mkdir -p /tmp/me295-paper-build
tectonic --outdir /tmp/me295-paper-build paper/William_Welch_ME295_Final_Paper.tex
```

The rebuilt PDF is `/tmp/me295-paper-build/William_Welch_ME295_Final_Paper.pdf`. Tectonic may download TeX packages on its first run. Paper compilation is separate from the offline research reproduction, which uses Python's standard library.

The final paper was edited to align its organization, terminology, and evidentiary interpretation with scholarly computer-vision and tool-using-agent papers. The evidence and score definitions are documented in `METHODS_AND_RESULTS.md`.

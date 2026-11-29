# Offline spatial scoring

Use this component only with sealed `kind=spatial` runs from the accompanying engine, normalized candidate boxes, and authorized independent reference boxes. It reads private evidence after inference. Run it from the root of the extracted kit on the evaluator account or process. The supplied historical count-only packet cannot be rematched. Recover original boxes before using this component for research.

## Check the scorer

```bash
python3 -B geometry/test_score.py
```

The eight tests cover inclusive IoU 0.5, empty predictions, missing references, unknown categories, repeated boxes, deterministic ties, crossing assignments, category-aware rematching, brute-force optimum comparisons on 144 small graphs, sealed full-geometry fixture integration and tamper detection. The generated demonstration uses synthetic boxes and no model calls.

## Prepare a private reference

Export reviewed geometry to a JSON object with keys `schema_version` (1), `data_kind` (`research` or `synthetic_fixture`, matching the runtime manifest), `category_map_sha256` (SHA-256 of the frozen numeric category mapping), and `cases` (array). Keep the reference outside the input manifest directory and outside the decision model's access. The engine has no reference option.

| Per-case field | Value |
|---|---|
| `id` | Runtime alias of the reviewed spatial case. |
| `frame`, `pts_us`, `frame_sha256` | Exact source frame index, timestamp in microseconds and frame-byte digest from the frozen runtime manifest. |
| `reference_source_sha256` | Digest of the original private annotation record. Retain the source and evaluator record locally so another reviewer can verify the join. |
| `objects` | Reviewed objects for the frame. Each has distinct nonempty string `id`, `box` as four normalized xyxy numbers, and integer `category`. Use −1 for unmapped or unknown categories. |

Omit an unreviewed case. Reserve an empty `objects` array for a source record explicitly documenting that zero objects were reviewed. Preserve the distinction in the local review log. Use the same coordinate convention and frozen category mapping on both sides. Check the mapping and source digests against their original bytes locally. This scorer checks frame identity and file seals, and records the declared reference and mapping provenance. For a prospective experiment, retain and timestamp the hash of the private reference file in the protocol before viewing decisions. A hash computed after seeing results cannot attest to blinding.

## Score a completed run

The following layout uses `$HOME/ME295/lab4-private/full-geometry` for a study you have produced from actual sources. Its runtime lock is `runtime/geometry.lock.json`, its sealed first spatial run is `runs/spatial-first`, and its private reference is `offline_only/geometry_gold.json`. Set these paths to the actual study when your local layout differs. All named inputs must already exist.

```bash
GEOMETRY_STUDY="$HOME/ME295/lab4-private/full-geometry"
python3 -B geometry/score.py \
  --lock "$GEOMETRY_STUDY/runtime/geometry.lock.json" \
  --gold "$GEOMETRY_STUDY/offline_only/geometry_gold.json" \
  --run "$GEOMETRY_STUDY/runs/spatial-first" \
  --out "$GEOMETRY_STUDY/offline_only/first-score.json"
```

Use additional `--run` arguments for the other policies and cases in the same trial. Alternatively, point `--runs` at a directory containing exclusively full-spatial case-run directories for this lock and this trial. Pass `--gold-sha256` with the pre-recorded digest when available. Each invocation requires a new output filename. Score reliability trials separately to preserve one observation per case/policy/mode.

## Read the output

- `case_rows` retains run seal, scene alias, split, terminal disposition, action/model counts, matched object IDs, exact counts and source availability. These private object-level records require local review. The scorer checks the run seal and event chain, lock identity, candidate artifact digest, source frame/PTS, and equality of emitted predictions with the original selected route.
- Primary figures use the common eligibility criterion of reviewed references and all three archived spatial routes available. This criterion must be fixed before outcomes for a prospective comparison. Escalations, failures and empty outputs on those otherwise eligible attempted cases emit no predictions in the unconditional analysis. The selected-only figures show conditional output quality alongside the unconditional totals. Missing reference cases, missing runs and incomplete route inventories are accounted separately. Missing runs are outside measured accuracy. A selected output from a partial inventory can still be scored descriptively.
- The matcher maximizes one-to-one eligible match count, then total IoU, using exact rational arithmetic on the normalized JSON numbers as interpreted by Python and a rectangular assignment algorithm. Geometry matches require IoU ≥ 0.5. The second assignment also requires equal mapped category. Unknown category −1 cannot match any category. Ties follow stable sorted candidate/reference IDs. Report all-reviewed denominators, mapped-reference sensitivity, category agreement on geometric pairs, matched/prediction Gold-support yield and conditional mean IoU. A zero denominator produces JSON null. Gold is partial, so these are reviewed-object measures. The scorer does not compute standard detector precision or F1.
- `paired_differences` reports right minus left counts and reviewed-object recall changes on common eligible cases within a split, with by-case and by-scene deltas. Confidence intervals require enough independent scenes. Replay stays out of the paired experimental comparisons.
- `retrospective_gold_oracle` computes independent best available routes for localization and class-aware count on each eligible case. Equal counts choose the alphabetically first route. These are offline upper bounds among the three cached predictions. The policy never reads them.
- Preserve the private output locally. After checking the input references and study scope, share only approved aggregate counts, coverage, missingness and paired deltas. Do not move private reference geometry, object IDs, or its score rows into the runtime package.

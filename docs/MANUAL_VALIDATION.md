# 2022 manual-model extraction and validation

The canonical manual baseline is:

`inputs/reference/manual_model/2022/Final Model- [Statewide_Mass Balance].xlsx`

The automated extractor reads the cached values and formulas from the workbook's `Overall` sheet. It does not modify or recalculate the workbook.

## Manual model map

- Crop: `B:Q`
- Grading: `R:AM`
- Washing: `AN:AR`
- Sorting: `AS:AZ`
- Paste processing: `BA:BV`
- Peeled processing: `BX:DF`
- Physical county rows: `8:27`
- `Other Counties`: row `28` (retained for audit; excluded from primary accuracy denominator)
- Statewide `Total`: row `30` (reported separately; excluded from primary accuracy denominator)

## Standalone extraction

```bash
python validation/extract_manual_2022.py \
  --workbook "inputs/reference/manual_model/2022/Final Model- [Statewide_Mass Balance].xlsx" \
  --output results/manual_extract_test
```

## Standalone comparison

```bash
python validation/validate_manual_2022.py \
  --reference results/manual_extract_test/manual_2022_reference.csv \
  --upstream-run results/baseline_verified \
  --downstream-run results/baseline_verified/downstream \
  --output results/manual_validation_test
```

For normal use, neither standalone command is necessary: `python run_bpdb.py --years 2022` performs both automatically after the end-to-end pipeline completes.

## Interpretation

The primary statistic is the fraction of nonzero manual county-level cells whose automated result is within 5% relative error. Zero-valued manual cells are evaluated separately as exact-zero matches. Statewide totals are not pooled with county rows because that would double-count information already represented by the counties.

## Multi-threshold validation and figures

The full 2022 comparison now reports automated-manual agreement at four relative-error thresholds: 1%, 2%, 5%, and 10%. It also reports the median absolute relative error and the 95th percentile absolute relative error for nonzero comparable county-level cells.

Manual zero-valued cells are handled separately:
- manual = 0 and automated = 0 -> exact-zero match
- manual = 0 and automated != 0 -> zero mismatch

The primary agreement percentages use only nonzero manual cells. Companion columns also report agreement including exact-zero matches.

For a normal full 2022 run, the validation outputs are written under:

`results/<run>/validation/2022/`

Key files:
- `cell_comparison.csv` - row-level manual vs automated values and relative errors
- `stage_threshold_summary.csv` - 1%, 2%, 5%, 10%, median ARE, and p95 ARE by stage
- `overall_summary.csv` / `overall_summary.json` - pooled full-pipeline metrics
- `statewide_comparison.csv` - statewide totals kept separate from the county-level accuracy denominator
- `figures/agreement_by_stage_threshold.png` and `.pdf`
- `figures/cumulative_agreement_curve.png` and `.pdf`

The stage-threshold figure compares how quickly each pipeline stage reaches high agreement as tolerance increases. The cumulative figure shows the pooled county-level agreement continuously from 0% to 10% relative-error tolerance, with 1%, 2%, 5%, and 10% highlighted.

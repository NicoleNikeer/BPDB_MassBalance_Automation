# BPDB publication recovery: first verified milestone

## Objective and current status

The objective is a correct, reproducible 2020–2023 analysis for publication. Recovering the historical 92% result is secondary. Keer recalls that this was an initial 2022 result, followed by fixes and agreement above 95%; later years and some errors remained unfinished.

**Completed:** isolated reproduction of January crop, grading, and washing outputs for all four years; explicit county-keyed verification; two numerical/model-implementation corrections; sorting-source extraction checks.

**Not completed:** publication validation of all processing outputs, organic quantification, facility allocation, uncertainty/sensitivity analysis, or final manuscript figures. Do not use the provisional tables as final publication estimates.

## Reproduction evidence

Fresh crop/grading/washing results for 2020, 2021, 2022, and 2023 match the saved January outputs exactly after normalizing county labels, with no changes to source PDFs. The 2023 run required an explicit floating-point acreage column for compatibility with the available pandas version. This preserved the archived numerical result.

A separate correction copy preserves that reproduced baseline. The revised runner processes explicit years in a new run directory, records commands and file hashes, and stops on the first failed stage. It cannot mistake a previous washed output for a crop input.

## Confirmed corrections

1. **Suppressed-county acreage allocation.** The pipeline's preliminary step assigned production/yield estimates to suppressed counties. A subsequent guard treated these temporary values as reported acreage and skipped the intended allocation of NASS's “Other Counties” planted total. The correction allocates the reported group total by PTAB production shares, without prematurely rounding shares. This is consistent with the existing allocation function's stated purpose and the available manual calculation. Original data are preserved.
2. **Washing mass conservation.** Washed mass is now calculated as accepted mass minus PEM minus soil. Previously, rounded percentages determined physical tonnage. Across county rows, the largest discrepancy in a single county was 204.30 source tons in 2020, 120.15 in 2021, 145.13 in 2022, and 254.18 in 2023. The corrected calculation closes these balances to the recorded precision and retains missing inputs as missing.
3. **Sorting extraction.** The PDF parser used the hue-tested-load column instead of total loads and read LU as solids. Correct positions were verified against PTAB table headings. Extracted variety totals now match county totals for all 18/19/20/21 counties in 2020/2021/2022/2023, respectively. This check covers extracted loads, not PPB matching or downstream process quantities.
4. **Execution reliability.** The verified runner uses the active Python interpreter, checks every stage's exit status, and isolates outputs. Grading now honors its supplied CSV/output paths. OCR is initialized only when image recognition is requested, allowing text-PDF extraction without an OCR-model dependency.

Five focused regression tests pass: group acreage conservation, washing balance/missingness, county-keyed comparison and zero handling, rejection of duplicate keys, and sorting column extraction.

## Agreement audit: provisional diagnostics

The following results compare corrected outputs with the available January `1Crop-YEAR.csv` and `2Grading-YEAR.csv` references. Rows are matched by normalized county name and variables by an explicit mapping. The measure is `abs(automated − manual) / abs(manual)` on finite pairs with nonzero manual values. County rows only; statewide totals and “Other Counties” aggregates are reported separately. Zero-reference pairs and missing pairs are recorded separately, without silently treating them as matches.

| Year | Crop: within 5% | Crop nonzero pairs | Grading: within 5% | Grading nonzero pairs | Missing grading pairs |
|---|---:|---:|---:|---:|---:|
| 2020 | 100.00% | 108 | 98.54% | 137 | 1 |
| 2021 | 100.00% | 114 | 96.32% | 136 | 7 |
| 2022 | 98.33% | 120 | 100.00% | 152 | 0 |
| 2023 | 100.00% | 126 | 96.00% | 150 | 13 |

All comparable zero-reference grading pairs match zero: 6, 9, 8, and 5 for 2020–2023. These pairs are excluded from the nonzero-relative-error percentages above. These percentages describe agreement with imperfect references, **not independent real-world accuracy**. They do not support a single whole-pipeline accuracy claim.

## Reference-table defects

- **2023 Yuba:** reference PEM is 387,098 source tons against 1,132 tons accepted. Its tomato percentage is 1,679%. These values are internally inconsistent. PTAB contains actual Yuba grading data, so this is not a reason to invent replacement reference values or drop the county silently.
- **Missing grading values:** 2021 Yolo and 2023 Tulare/Yolo have missing components. Some other missing reference values remain. See cell-level audit.
- **2022 suppressed counties:** the manual planted allocations for Santa Clara (1,192.86 acres) and Tulare (1,289.60 acres) sum to 2,482.46 acres, exceeding NASS's reported 2,480-acre group. The proportional allocation gives Tulare approximately 1,287.14 acres. Its two remaining >5% crop discrepancies concern the very small residual unharvested acreage and associated loss.
- **Statewide reference percentages:** several totals appear to sum county percentages rather than calculate the corresponding weighted ratio. Such totals must not enter an agreement denominator as valid physical quantities.

Reference corrections must be recorded separately and supported by source equations or independent calculations. We must not overwrite a manual reference with automated results and call the resulting agreement validation.

## Effect of the acreage correction

These are diagnostic source-unit quantities, not final manuscript tonnes. The publication unit conversion still needs an explicit audit.

| Year | Reproduced unharvested tomato loss | Corrected loss | Difference |
|---|---:|---:|---:|
| 2020 | 326,344.93 | 336,869.07 | +10,524.14 |
| 2021 | 143,988.26 | 144,001.12 | +12.86 |
| 2022 | 279,714.35 | 279,620.10 | −94.25 |
| 2023 | 782,680.89 | 782,680.89 | 0.00 |

This illustrates why maximizing an agreement percentage cannot substitute for checking the data and mass-flow equations.

## Remaining publication decisions and checks

### Processing definitions
- Sorting currently separates `PPB < 4` and `PPB > 4`, leaving equality unassigned, while the manuscript specifies `PPB >= 4` for peeled products. Correct and test the boundary along with missing-PPB routing.
- The old sorting code uses a fixed county list and 2022 defaults. Use the verified year-specific extraction and audit guide matching, duplicate variety keys, unmatched loads, and provenance of every PPB value. Reusing 2022 guides across other years must be declared and justified.
- The peeled runner uses the gross `Tomatoes + PEM` input although its comment describes tomatoes after removing PEM and soil. Reconcile against the model's physical stage definition and manual processing calculations before publishing.
- **Seed-stream question for Mariana:** the manuscript specifies a 35:65 seed-to-peel ratio. The code instead calculates a peel-derived ratio relative to total peeling input and multiplies that ratio by the slurry intermediate. These are different mathematical definitions. Confirm the intended equation, material basis (including moisture), and applicability of the cited ratio before selecting a final seed estimate. The cited article is Maciejczyk et al., DOI `10.3390/molecules31010053`; its full contents were not successfully retrieved during this session, so the ratio's basis has not been independently verified.
- Check whether the manuscript's definition of “fraction above threshold” means whole affected-fruit fractions or threshold excess in each grading bin. Current code behavior must be stated explicitly before any model change.

### Validation and publication outputs
- Verify source units, retain raw source quantities, and apply one explicit conversion for publication tonnes.
- Rebuild an independent reference for defective/missing cells from documented equations and source tables. Retain exclusions and missing coverage in the validation report.
- Test conservation and nonnegativity across sorting, paste, and peeled pathways; audit statewide aggregation separately.
- Locate and verify organic inputs, facility-throughput assumptions, and spatial allocation before claiming Fresno/Merced rankings.
- Add supported uncertainty ranges only after the deterministic model is specified. Then generate the planned uncertainty, headline-robustness, and sensitivity figures.

## Files and reproducibility

The companion `BPDB_publication_working` package contains the corrected working source, copied source PDFs, original manual reference CSVs marked unverified, the fresh run manifest/logs, audit tables, sorting-source reconciliation, and test code. Its documented runner covers **crop, grading, and washing only**. Legacy processing files remain for inspection and are not validated publication code.

All source archive files remain unchanged.

## 2026-09-13 end-to-end packaging update

The cleaned working copy now includes an end-to-end software path for all four years:

`crop -> grading -> washing -> sorting -> paste/peeled processing`.

The sorting/paste/peeled scientific calculation modules are copied unchanged from the original user-supplied archive. A new orchestration layer connects the verified upstream outputs to those original functions and records year-specific PPB assignment provenance and county mass-balance checks.

Current downstream runs close county mass balances to <= 0.02 source tons. These downstream outputs remain **provisional scientific results**, not independently validated results, because the seed/slurry interpretation, whole-peeled denominator/order, and cross-year use of the 2022 PPB reference remain publication decisions.

## 2026-09-13: full 2022 manual-model validation added

The original `Final Model- [Statewide_Mass Balance].xlsx` is now preserved under `inputs/reference/manual_model/2022/` and used as the canonical 2022 manual baseline. `validation/extract_manual_2022.py` extracts county-level manual outputs and formulas from the `Overall` sheet; `validation/validate_manual_2022.py` compares them with the automated end-to-end pipeline. Current full-pipeline automated-vs-manual agreement is 794/798 = 99.50% within 5% on nonzero county-level comparable cells. This measures automation fidelity to the manual model, not independent real-world predictive accuracy.

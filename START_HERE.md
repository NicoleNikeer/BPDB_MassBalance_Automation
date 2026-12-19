# Updated BPDB hybrid run, 2020–2023

The pipeline completed crop, grading, washing, hybrid PPB sorting, paste processing, peeled processing, and manual-reference comparisons for all four years. Results use `hybrid_best_available`: same-year guide evidence, then the 2022 master, documented exceptions, and the generic PPB fallback.

## Agreement with the supplied manual model

| Year | Cells within 5% / nonzero comparable cells | Within 1% | Within 2% | Within 5% | Finite comparison coverage |
|---|---:|---:|---:|---:|---:|
| 2020 | 534/535 | 92.71% | 99.25% | 99.81% | 100.00% |
| 2021 | 527/532 | 93.61% | 99.06% | 99.06% | 99.83% |
| 2022 | 602/604 | 90.89% | 97.68% | 99.67% | 100.00% |
| 2023 | 606/609 | 93.76% | 99.01% | 99.51% | 99.39% |

Agreement is the percentage of finite county-level pairs with nonzero manual values satisfying abs(automated − manual) / abs(manual) <= tolerance. Manual zeros are evaluated separately; missing values are excluded, and statewide/Other Counties aggregate rows are excluded from the primary denominator. Coverage counts finite zero and nonzero pairs relative to the supplied county reference cells. The metric pools all six stages and gives each comparable cell equal weight. It is automation agreement with the manual model, not independent predictive accuracy or mass-weighted accuracy.

The supplied documentation flags a 2020 duplicate-Solano workbook issue, historical downstream routing assumptions for 2021/2023, and 2023 missing/misaligned reference cells. Full-scope comparisons were requested explicitly by the supplied runner; their high agreement does not resolve these reference-quality limitations. The 2022 model is the project's primary full-pipeline reference. Workbook cache checks are in verification.json; they verify cached values, not the correctness or freshness of Excel formulas.

## Calculation correction needed to finish the run

The archive's washing code computed washed tonnage from rounded percentages despite its comment saying that tonnage should conserve mass. The original run failed the downstream balance check (2020 Fresno: +159.75 source tons). Only the washed-tonnage assignment was changed:

    washed = accepted − PEM − soil

Your updated PEM = mold + green + 0.5 × MOT and soil = 0.01 × (accepted − PEM) + 0.5 × MOT equations are retained, including their existing rounding. All grading formulas and downstream scientific formulas are retained. The completed results therefore use the supplied updates plus this explicitly documented correction. run_audit/ contains the original washing source, the one-line diff, and outputs/logs from the failed as-supplied run. The original ZIP remains unchanged.

Independent checks recomputed all annual 1/2/5/10% agreement counts from cell-level values and confirmed washing balances and the existing downstream county tolerance (<0.061 source tons). The PPB source-label defect has now been corrected: cross_year_ppb_reference compares the effective guide year with the model year, and is False for generic defaults or exceptions without a resolved guide. All 14 PPB selection tests pass, including fixed cross-year, same-year, fallback, and generic-default cases; the washing conservation test also passes. Rebuilt hybrid assignments for all four years match the saved PPB values, routing, and flags, so the generated hybrid numerical results and agreement percentages remain unchanged. Other legacy tests tied to historical saved runs were not treated as checks of this new run.

## Run it again on Windows

1. Open BPDB_hybrid_ready and double-click RUN_HYBRID.cmd. It finds Python, checks dependencies, installs missing dependencies locally if needed (requires internet), and generates a fresh timestamped results folder. Python must already be installed, or the Codex bundled runtime available.
2. For command-line use, open a terminal in BPDB_hybrid_ready, install requirements into your Python environment, then run:

    python run_bpdb.py --years 2020 2021 2022 2023 --ppb-scenario hybrid_best_available

For future grading/washing edits, run the full command. The --reuse-upstream option would reuse the old grading/washing results and should only be used for PPB-only changes.

## Where to find the generated data

Within BPDB_hybrid_ready/results/hybrid_mass_conserving_20261015/:

- YEAR/: raw extractions and crop/grading/washing CSVs plus stage logs.
- downstream/YEAR/county_processing_results.csv: combined county results through final processing.
- downstream/YEAR/statewide_terminal_outputs.csv: statewide terminal streams in original source tons; no publication unit conversion was applied.
- downstream/YEAR/ppb_assignments_YEAR_FOR_REVIEW.csv: hybrid source assignment and routing provenance.
- downstream/YEAR/county_balance_checks.csv: downstream conservation checks.
- validation/YEAR/stage_threshold_summary.csv: agreement by stage at 1/2/5/10%.
- validation/YEAR/cell_comparison.csv: every comparison, including missing values and errors.
- validation/YEAR/figures/: PNG/PDF agreement figures.
- run_manifest.json: scenario and execution metadata (original execution paths refer to the working copy used here).

The top-level hybrid_accuracy_summary.csv, hybrid_accuracy_by_stage.csv, and hybrid_discrepancies_and_missing.csv collect results across years. Historical scientific assumptions concerning seeds/slurry, whole-peeled processing, and PPB references remain subject to research review. No manual reference values or source PDFs were modified.

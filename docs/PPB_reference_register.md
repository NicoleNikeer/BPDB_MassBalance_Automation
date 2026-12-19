# PPB reference register and manual-method comparison

Prepared 2026-09-29. This register separates guide evidence, processing assumptions, and saved run assignments. It compares the automated pipeline with the PPB wording in `Main Manuscript-09292026.docx` and `Supplementary-09292026.docx`, and checks relevant rules in the preserved sorting script. It does **not** certify that the manual workbooks use the same variety-level values.

## 1. Guide references used

Paths are relative to `00_BPDB_Canonical/`. Under `inputs/sorting/ppb_reference/<year>/`, `source/` holds PDFs, `extracted/` holds source rows, and `master.csv` holds prepared PPB values.

| Reference year | Source PDFs | Extracted source rows | Role in hybrid | Role in shared-2022 |
|---|---|---|---|---|
| 2020 | `AgSeeds_2020_Variety_Guide.pdf` | `agseed_2020_source_rows.csv` | Primary for 2020 | Not selected |
| 2021 | `AgSeeds_2021_Variety_Guide.pdf` | `agseed_2021_source_rows.csv` | Primary for 2021 | Not selected |
| 2022 | `2022_Variety_Guide.pdf`; `2022 TSL PTOM VARIETY GUIDE.pdf` | `agseed_2022_source_rows.csv`; `tsl_2022_source_rows.csv` | Primary for 2022; fallback for unresolved varieties in other years | Primary for every year |
| 2023 | `TSL_2023_Processing_Tomato_Variety_Guide.pdf` | `tsl_2023_source_rows.csv` | Primary for 2023 | Not selected |

Guide edition and laboratory/trial year are distinct: configuration records AgSeeds 2020/2021/2022 laboratory years as 2019/2020/2021 and TS&L 2023 trial/laboratory year as 2022. Do not label all values same-year measurements.

## 2. Rules to compare with the manual writing and calculations

| Item | Saved automated approach | Current manuscript/supplementary wording | Comparison / required decision |
|---|---|---|---|
| Annual delivery data | `inputs/sorting/varieties_YYYY.csv`: annual county–variety loads from PTAB | Annual PTAB variety-load records | Aligned in description; verify the exact manual input version separately. |
| Numerical guide PPB | Retain numeric guide values in prepared reference | Numeric PPB retained directly | Aligned in stated rule; confirm variety-level values. |
| Category proxies | Thin 4.86; Intermediate/Medium 3.97; Thick 3.10 | Same three values explicitly stated | Aligned in stated rule. Preserved sorting script also defines these values. Their scientific justification is a separate question from code agreement. |
| Guide year selection | Hybrid: same-year master then 2022 fallback. Shared-2022: 2022 master for all years | PPB paragraph cites seed guides but does not specify this annual hierarchy | Must explicitly select and describe the scenario; citation of seed guides alone is insufficient. |
| Multiple guide sources | 2022 builder prefers resolved AgSeeds value, otherwise TS&L; records route conflicts | PPB paragraph does not explain guide precedence | Confirm the manual precedence and document it. |
| Legacy exceptions | `inputs/sorting/ppb_reference/2022/legacy_exceptions.csv`; carried historical assignments when guides unresolved; pending exception review | PPB paragraph says unresolved varieties receive 3.10; does not detail exception list | Compare the complete exception list with manual overrides. Do not call exceptions direct PDF extraction or independently verified manual evidence. |
| Generic default | PPB 3.10 only after scenario guide lookups and applicable exceptions fail | Unresolved varieties assigned PPB 3.10 | Value agrees; verify the definition of unresolved and the order of operations. |
| Routing boundary | Prepared routing: paste <4, peeled >=4 | Methods state <4 / >=4, but other text and SUMIF examples say >4 for peeled | Reconcile all writing and inspect manual formulas at PPB exactly 4. Do not assume the workbook implements the Methods wording. |
| Historical interpretation | Hybrid can alter assignments even though processing equations are inherited | Current wording does not distinguish inherited rules from updated guide coverage | Shared code ancestry does not establish identical PPB inputs or output routing. |

Evidence: `build_ppb_reference.py` (`PROXIES`, `parse_ppb`, guide precedence); `pipeline/ppb_reference.py` (scenario matching); `config/ppb_hybrid_best_available.json`; `config/ppb_fixed_2022.json`; `pipeline/downstream_original/sorting/extract_sorting_agseed_and_tslseed_v2.py` (`assign_ppb_value_only`, historical default/override behavior). The preserved script is evidence of implementation history, not proof of the particular manual workbook version used.

## 3. Actual saved assignments to review

See [PPB variety comparison](PPB_variety_comparison.md) for every modeled variety, aggregated across counties within each year, with both scenario values and source evidence. Manual values are explicitly unverified. Counts below compare saved assignments; they are not accuracy or validation percentages.

| Model year | Varieties compared | Different PPB | Different paste/peeled route | Loads with different route |
|---|---:|---:|---:|---:|
| 2020 | 146 | 74 | 12 | 21525 |
| 2021 | 142 | 74 | 7 | 28109 |
| 2022 | 146 | 0 | 0 | 0 |
| 2023 | 120 | 60 | 15 | 58099 |

The assignment source files are `results/run_20260924_102832/downstream/YYYY/ppb_assignments_YYYY_FOR_REVIEW.csv` (hybrid) and `results/shared_2022_control_test/downstream/YYYY/ppb_assignments_YYYY_FOR_REVIEW.csv` (shared-2022). The paired `sorting_assignments.csv` files contain the same data in these saved runs. Loads are delivered-load counts, not mass; the route comparison is not a product-tonnage comparison.

## 4. Complete the manual reconciliation

For each differing or exceptional assignment, record the actual manual PPB, workbook/script version, worksheet/cell or code location, guide edition/page, and reason for any override. Then classify agreement as same value, different value but same route, or different route. Resolve scenario and source precedence before updating manuscript claims. Also review defaults and proxies even when both automated scenarios agree: agreement between scenarios does not validate the source assumption.

For manuscript methods, distinguish (1) PDF-reported numerical PPB, (2) numerical proxies derived from qualitative guide categories, (3) documented historical exceptions, and (4) generic defaults. The archived 2022 build manifest records 75 direct-numeric and 74 category-proxy assignments across 149 master varieties; that is the guide-master inventory, not the annual PTAB variety count.

This file and its companion are review documents only. Existing inputs, masters, assignments, and validation outputs have not been modified.

## 5. Other info

### Hybrid versus shared-2022 comparison

The existing comparison files are in:

`results/_archive/reference_runs/hybrid_best_available_20260923/`

| File | Contents |
|---|---|
| `changed_assignments_vs_shared2022.csv` | Detailed records where hybrid and shared-2022 assign different PPB values. |
| `hybrid_changes_vs_shared2022.csv` | Annual summary of changed records and affected loads. |

**Each detailed row represents one model year × county × variety.** A variety appears multiple times if it was delivered in several counties. Unchanged varieties are excluded; there are no 2022 rows because the scenarios give identical PPB assignments that year.

Key columns:

| Column | Meaning |
|---|---|
| `model_year`, `County`, `Variety`, `#Loads` | Delivery year, county, variety, and number of loads |
| `PPB` | Hybrid PPB value |
| `baseline_shared2022_PPB` | Shared-2022 PPB value |
| `PPB_source`, `baseline_shared2022_source` | Source used by each scenario |
| `reference_tier` | Hybrid source tier: same-year guide, 2022 fallback, exception, or default |
| `source_pdf`, `pdf_page` | Supporting guide location, where available |
| `route_changed_vs_shared2022` | Whether the PPB difference changes paste/peeled routing |

A PPB difference does not always change the processing route. These files compare **two automated scenarios**, not automated versus verified manual-model PPB values.

For **all delivered varieties**, including unchanged assignments, use each scenario’s annual `downstream/YYYY/ppb_assignments_YYYY_FOR_REVIEW.csv`.
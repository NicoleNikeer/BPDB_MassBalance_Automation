# BPDB canonical project

This folder is the consolidated working project. It merges the historical-guide project with the best-available hybrid PPB update.

## Use one runner

Use `run_bpdb.py` for normal work. The old experimental wrappers are preserved under `archive/legacy_tools/` and are not needed for routine runs.

### PPB scenario 1: hybrid_best_available (current development scenario)

```bash
python run_bpdb.py --years 2020 2021 2022 2023 \
  --ppb-scenario hybrid_best_available
```

Reference hierarchy:

1. same-year available guide;
2. complete 2022 master for unresolved varieties;
3. documented legacy exception when present;
4. generic PPB=3.10 fallback.

Current same-year sources:

| Model year | Same-year primary reference |
|---|---|
| 2020 | AgSeeds 2020 |
| 2021 | AgSeeds 2021 |
| 2022 | AgSeeds + TS&L 2022 |
| 2023 | TS&L 2023 |

For 2020/2021/2023, unresolved varieties may fall back to the complete 2022 master. The assignment output records the tier in `reference_tier`.

### PPB scenario 2: shared_2022 (frozen baseline)

```bash
python run_bpdb.py --years 2020 2021 2022 2023 \
  --ppb-scenario shared_2022
```

All model years use the complete 2022 PPB master. Keep this scenario for reproducing the original modeling assumption and comparing against the development scenario.

## Faster PPB-only rerun

PPB changes affect sorting and downstream processing, not crop/grading/washing. To reuse an existing upstream run:

```bash
python run_bpdb.py --years 2020 2021 2022 2023 \
  --ppb-scenario hybrid_best_available \
  --reuse-upstream results/run_20260914_101048 \
  --run-name hybrid_recheck_01
```

This creates a fresh result folder. It does not overwrite the reused upstream calculation folder.

## Active PPB files

```text
inputs/sorting/
├── varieties_2020.csv
├── varieties_2021.csv
├── varieties_2022.csv
├── varieties_2023.csv
└── ppb_reference/
    ├── 2020/master.csv
    ├── 2021/master.csv
    ├── 2022/master.csv
    └── 2023/master.csv
```

`master.csv` is one row per guide variety. The annual assignment table is generated at runtime and saved under:

```text
results/<run>/downstream/<year>/ppb_assignments_<year>_FOR_REVIEW.csv
```

Do not replace a master file with an annual assignment file; they have different roles.

## Active configurations

Only these two configs are active for normal use:

```text
config/ppb_fixed_2022.json
config/ppb_hybrid_best_available.json
```

Older experimental configs are under `archive/old_configs/`.

## Manual validation

The automated-vs-manual comparison uses:

```text
inputs/reference/manual_model/<year>/extracted/manual_<year>_reference.csv
```

The manual workbook is a separate reference from the PPB guide master. If Mariana edits a manual workbook, re-extract/recalculate the intended manual reference before treating the comparison as final.

The known 2023 manual-reference layout issue (blank Tulare/Yolo downstream cells and Yuba row alignment) is not fixed simply by changing PPB inputs.

## Collaborator review

The current Mariana hybrid review package has been unpacked under:

```text
collaborator_review/Mariana_Hybrid_PPB_Review/
```

It contains the exact annual assignment review files and source guides for the hybrid scenario.

## Preserved history

Older wrappers, configs, reviews, backups and documentation are retained under `archive/`. They are preserved for provenance but should not be used as the main workflow.

## Tested after consolidation

The canonical runner was smoke-tested for both `shared_2022` and `hybrid_best_available` using the existing 2022 upstream outputs. A full 2022 hybrid validation reproduced 600/604 nonzero county-level comparisons within 5% (99.337748%). See `audit_canonical/SMOKE_TESTS.md`.

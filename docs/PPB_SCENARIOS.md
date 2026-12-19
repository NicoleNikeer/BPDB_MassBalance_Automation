# PPB scenarios

## shared_2022

Configuration: `config/ppb_fixed_2022.json`

Every model year joins its own PTAB county-variety-load observations to the complete 2022 PPB reference. Unresolved entries use the explicitly configured exception/default policy.

## hybrid_best_available

Configuration: `config/ppb_hybrid_best_available.json`

For each model year, assignment precedence is:

1. selected same-year master if it resolves the variety;
2. 2022 master if unresolved and the target year is not 2022;
3. configured legacy exception;
4. generic default PPB=3.10.

The runtime assignment table records `same_year_guide_resolved`, `fallback_guide_resolved`, `effective_ppb_reference_year`, and `reference_tier` so the provenance is auditable.

### Current primary sources

- 2020: AgSeeds 2020 (lab data year 2019)
- 2021: AgSeeds 2021 (lab data year 2020)
- 2022: AgSeeds + TS&L 2022
- 2023: TS&L 2023 (based on 2022 trial lab numbers)

The absence of TS&L 2020/2021 and AgSeeds 2023 is handled by the explicit 2022 fallback, not by pretending those missing guides were available.

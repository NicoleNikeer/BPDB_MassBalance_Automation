#!/usr/bin/env python3
"""Monte Carlo uncertainty + sensitivity analysis for BPDB MC v2.

MC v2 starts from the already-resolved hybrid downstream run. OCR, crop
extraction, grading, washing, and PPB routing are not rerun for every draw.

Evidence-informed treatment:
- observed paste-route solids heterogeneity is propagated as fixed county-year
  tonnage-weighted PTAB Avg_Solids;
- final paste solids, peeling loss, and seed share use bounded distributions;
- finisher loss uses equally weighted discrete reported values;
- vine biomass uses four equally weighted alternative formulations.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from parameterized_processing import (
    calculate_paste_processing_parameterized,
    calculate_peeled_processing_parameterized,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEFAULT_SOURCE = ROOT / "results" / "hybrid_mass_conserving_20261015" / "downstream"
DEFAULT_CONFIG = HERE / "parameters.json"
YEARS = (2020, 2021, 2022, 2023)

PASTE_TERMINAL = [
    "Pomace_By-product 3.1",
    "Paste_Filling/Packing",
    "TWC_By-product NQ",
]
PEELED_TERMINAL = [
    "Damaged Fruit/Unpeeled tomatoes_By-product 4.2",
    "Peels_By-product 4.1",
    "Whole peeled_Canning",
    "Diced Tomatoes_Bulk Diced Packaging",
    "Seeds_By-product 4.3.1",
    "Sorted defects + Slurry_By-product 4.3",
]
TERMINAL = PASTE_TERMINAL + PEELED_TERMINAL
VINE_OUTPUT = "Vine_Biomass_MC"
UNCERTAINTY_OUTPUTS = TERMINAL + [VINE_OUTPUT]


def sample_one(rng: np.random.Generator, spec: dict):
    """Sample one value from triangular, uniform, or discrete specification."""
    dist = spec["distribution"].lower()

    if dist == "discrete":
        values = spec["values"]
        probabilities = spec.get("probabilities")
        if probabilities is None:
            probabilities = [1.0 / len(values)] * len(values)
        if len(probabilities) != len(values):
            raise ValueError("Discrete probabilities must match number of values")
        if not np.isclose(sum(probabilities), 1.0):
            raise ValueError("Discrete probabilities must sum to 1")
        value = rng.choice(np.array(values, dtype=object), p=probabilities)
        return value.item() if hasattr(value, "item") else value

    low = float(spec["low"])
    high = float(spec["high"])
    center = float(spec["analysis_center"])

    if dist == "triangular":
        return float(rng.triangular(low, center, high))
    if dist == "uniform":
        return float(rng.uniform(low, high))

    raise ValueError(f"Unsupported distribution: {dist}")


def numeric_parameter_set_from_config(config: dict, mode: str) -> dict[str, float]:
    """Return deterministic numeric reference values for legacy/analysis mode."""
    params = {}
    for name, spec in config["active_parameters"].items():
        if mode == "legacy":
            params[name] = float(spec["legacy_baseline"])
        elif mode == "analysis":
            params[name] = float(spec["analysis_center"])
        else:
            raise ValueError(mode)
    return params


def draw_parameter_sets(config: dict, n_draws: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    numeric_active = config["active_parameters"]
    categorical_active = config.get("categorical_parameters", {})

    for draw in range(n_draws):
        row = {"draw": draw}
        for name, spec in numeric_active.items():
            row[name] = sample_one(rng, spec)
        for name, spec in categorical_active.items():
            row[name] = sample_one(rng, spec)
        rows.append(row)

    return pd.DataFrame(rows)


def load_year_inputs(source_root: Path, year: int) -> pd.DataFrame:
    path = source_root / str(year) / "sorting_and_washed_inputs.csv"
    if not path.exists():
        raise FileNotFoundError(
            f"Missing {path}. Point --source-downstream to a completed downstream run."
        )
    return pd.read_csv(path)


def load_paste_solids_by_county(
    source_root: Path,
    year: int,
) -> tuple[dict[str, float], pd.DataFrame]:
    """Load fixed county-year paste initial solids from resolved routing output.

    Only paste-routed rows are used. PTAB Avg_Solids is tonnage-weighted by
    ``source_tons`` within county. Avg_Solids is stored as percent (e.g. 5.07)
    and converted to a mass fraction (0.0507) for processing equations.
    """
    candidates = [
        source_root / str(year) / f"ppb_assignments_{year}_FOR_REVIEW.csv",
        source_root / str(year) / "sorting_assignments.csv",
    ]
    path = next((p for p in candidates if p.exists()), None)
    if path is None:
        raise FileNotFoundError(
            f"No PPB/sorting assignment file found for {year} under "
            f"{source_root / str(year)}"
        )

    df = pd.read_csv(path)
    required = {"County", "route", "Avg_Solids", "source_tons"}
    missing_cols = required - set(df.columns)
    if missing_cols:
        raise ValueError(
            f"{path} missing required columns: {sorted(missing_cols)}"
        )

    paste = df[df["route"].astype(str).str.lower().eq("paste")].copy()
    paste["Avg_Solids"] = pd.to_numeric(paste["Avg_Solids"], errors="coerce")
    paste["source_tons"] = pd.to_numeric(paste["source_tons"], errors="coerce")
    paste = paste.dropna(
        subset=["County", "Avg_Solids", "source_tons"]
    )
    paste = paste[paste["source_tons"] > 0].copy()

    if paste.empty:
        raise ValueError(f"No usable paste-routed solids rows found in {path}")

    paste["County_key"] = paste["County"].astype(str).str.upper()

    paste["weighted_solids"] = (
        paste["Avg_Solids"] * paste["source_tons"]
    )

    weighted_percent = (
        paste.groupby("County_key")["weighted_solids"].sum()
        / paste.groupby("County_key")["source_tons"].sum()
    )

    weighted_fraction = weighted_percent / 100.0

    # Recreate the groupby iterator for the audit table. This is kept separate
    # from the vectorized weighted-mean calculation above for compatibility
    # with older pandas versions.
    grouped = paste.groupby("County_key", sort=True)

    audit_rows = []
    for county, g in grouped:
        weighted = float(
            (g["Avg_Solids"] * g["source_tons"]).sum()
            / g["source_tons"].sum()
        )
        audit_rows.append({
            "year": year,
            "County": county,
            "paste_route_rows": int(len(g)),
            "paste_source_tons": float(g["source_tons"].sum()),
            "paste_initial_solids_percent": weighted,
            "paste_initial_solids_fraction": weighted / 100.0,
        })

    audit = pd.DataFrame(audit_rows)
    return weighted_fraction.to_dict(), audit


def calculate_vine_biomass(
    base: pd.DataFrame,
    scenario: str,
) -> float:
    """Calculate statewide vine biomass using one accepted formulation.

    The four formulations follow the 'Copy of Overall' scenario logic agreed
    for MC v2. They are alternative formulations of the same vine-biomass
    quantity and are sampled categorically with equal probability.

    Scenario 1: f = 2 / county yield; vine = X/(1-f)*f
    Scenario 2: f = 4 / county yield; vine = X/(1-f)*f
    Scenario 3: f = 0.42;            vine = X/(1-f)*f
    Scenario 4: vine = 0.30 * X  (original 30%-of-tomato-mass approach)

    X is the county unharvested-tomato byproduct quantity used by the original
    workbook scenario calculations.
    """
    yield_col = "D - Yield (NASS)_Overall"
    x_col = "Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall"

    missing = [c for c in (yield_col, x_col) if c not in base.columns]
    if missing:
        raise ValueError(
            f"Cannot calculate vine biomass; missing columns: {missing}"
        )

    x = pd.to_numeric(base[x_col], errors="coerce").fillna(0.0)
    y = pd.to_numeric(base[yield_col], errors="coerce")

    scenario = str(scenario)

    if scenario == "scenario_1":
        valid = y.notna() & (y > 2.0)
        f = 2.0 / y[valid]
        vines = x[valid] / (1.0 - f) * f
    elif scenario == "scenario_2":
        valid = y.notna() & (y > 4.0)
        f = 4.0 / y[valid]
        vines = x[valid] / (1.0 - f) * f
    elif scenario == "scenario_3":
        f = 0.42
        vines = x / (1.0 - f) * f
    elif scenario == "scenario_4":
        vines = x * 0.30
    else:
        raise ValueError(f"Unknown vine scenario: {scenario}")

    return float(vines.sum())


def run_parameter_set(
    base: pd.DataFrame,
    params: dict,
    *,
    paste_solids_by_county: dict[str, float] | None = None,
    legacy_mode: bool = False,
) -> tuple[pd.DataFrame, dict]:
    net_paste = "Tomatoes - (PEM + Soil)_Tomatoes for Paste"
    net_peeled = "Tomatoes - (PEM + Soil)_Tomatoes for Peeled"

    # Canonical peeled processor needs TOTAL to derive statewide seed ratio.
    total_row = {"County": "TOTAL", net_peeled: base[net_peeled].sum()}
    processed = pd.concat(
        [base.copy(), pd.DataFrame([total_row])],
        ignore_index=True,
    )

    processed, paste_cols = calculate_paste_processing_parameterized(
        processed,
        paste_initial_solids_by_county=(
            None if legacy_mode else paste_solids_by_county
        ),
        legacy_paste_initial_solids=0.05,
        final_paste_solids=float(params["final_paste_solids"]),
        pomace_finisher_loss=float(params["pomace_finisher_loss"]),
    )
    processed, peeled_cols = calculate_peeled_processing_parameterized(
        processed,
        peeling_loss=float(params["peeling_loss"]),
        seed_share_in_peel_seed=float(params["seed_share_in_peel_seed"]),
    )

    processed = processed[processed["County"].ne("TOTAL")].copy()

    values = processed[paste_cols + peeled_cols].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise AssertionError("Non-finite processing output")
    if (processed[paste_cols + peeled_cols] < 0).any().any():
        raise AssertionError("Negative processing output")

    checks = pd.DataFrame({"County": processed["County"]})
    checks["washed_split_residual"] = (
        processed[net_paste]
        + processed[net_peeled]
        - processed["tons_Overall_L - Washed tomatoes (Calculated)"]
    )
    checks["paste_residual"] = (
        processed[net_paste] - processed[PASTE_TERMINAL].sum(axis=1)
    )
    checks["peeled_residual"] = (
        processed[net_peeled] - processed[PEELED_TERMINAL].sum(axis=1)
    )
    checks["combined_excess"] = (
        processed["K - PEM_Overall"]
        + processed["tons_Soil_BPNQ"]
        + processed[TERMINAL].sum(axis=1)
        - processed["G - Accepted_Overall"]
    )

    metrics = {name: float(processed[name].sum()) for name in TERMINAL}
    metrics.update({
        "max_abs_washed_split_residual": float(
            checks["washed_split_residual"].abs().max()
        ),
        "max_abs_paste_residual": float(
            checks["paste_residual"].abs().max()
        ),
        "max_abs_peeled_residual": float(
            checks["peeled_residual"].abs().max()
        ),
        "max_abs_combined_excess": float(
            checks["combined_excess"].abs().max()
        ),
    })
    return processed, metrics


def summarize_uncertainty(
    results: pd.DataFrame,
    analysis_reference: pd.DataFrame,
) -> pd.DataFrame:
    rows = []
    for year, group in results.groupby("year"):
        ref = analysis_reference.loc[
            analysis_reference["year"] == year
        ].iloc[0]
        for output in UNCERTAINTY_OUTPUTS:
            s = group[output]
            rows.append({
                "year": int(year),
                "output": output,
                "analysis_reference_tons": float(ref[output]),
                "mean_tons": float(s.mean()),
                "median_tons": float(s.median()),
                "p2_5_tons": float(s.quantile(0.025)),
                "p97_5_tons": float(s.quantile(0.975)),
                "min_tons": float(s.min()),
                "max_tons": float(s.max()),
            })
    return pd.DataFrame(rows)


def spearman_sensitivity(
    results: pd.DataFrame,
    parameter_names: list[str],
) -> pd.DataFrame:
    """Rank-correlation sensitivity for ordered numeric parameters only."""
    rows = []
    for year, group in results.groupby("year"):
        ranked = group[parameter_names + TERMINAL].rank(method="average")
        corr = ranked.corr(method="pearson")
        for output in TERMINAL:
            for param in parameter_names:
                rho = float(corr.loc[param, output])
                rows.append({
                    "year": int(year),
                    "output": output,
                    "parameter": param,
                    "spearman_rho": rho,
                    "abs_spearman_rho": abs(rho),
                })
    return pd.DataFrame(rows).sort_values(
        ["year", "output", "abs_spearman_rho"],
        ascending=[True, True, False],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-downstream",
        type=Path,
        default=DEFAULT_SOURCE,
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument(
        "--years",
        nargs="+",
        type=int,
        default=list(YEARS),
    )
    parser.add_argument("--draws", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=20261014)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "results" / "monte_carlo_v2",
    )
    parser.add_argument(
        "--balance-tolerance",
        type=float,
        default=0.061,
        help="Canonical county-level combined mass-balance tolerance in source tons.",
    )
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    numeric_names = list(config["active_parameters"].keys())
    categorical_names = list(
        config.get("categorical_parameters", {}).keys()
    )
    source_root = args.source_downstream.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    bases = {
        year: load_year_inputs(source_root, year)
        for year in args.years
    }

    solids_by_year = {}
    solids_audit = []
    for year in args.years:
        mapping, audit = load_paste_solids_by_county(
            source_root,
            year,
        )
        solids_by_year[year] = mapping
        solids_audit.append(audit)

    pd.concat(solids_audit, ignore_index=True).to_csv(
        out / "paste_initial_solids_by_county_year.csv",
        index=False,
    )

    # Deterministic references.
    legacy_params = numeric_parameter_set_from_config(
        config,
        "legacy",
    )
    analysis_params = numeric_parameter_set_from_config(
        config,
        "analysis",
    )

    legacy_rows = []
    analysis_rows = []

    analysis_vine_scenario = config["analysis_reference"][
        "vine_scenario"
    ]

    for year, base in bases.items():
        _, legacy_metrics = run_parameter_set(
            base,
            legacy_params,
            legacy_mode=True,
        )
        legacy_rows.append({
            "year": year,
            **legacy_params,
            **legacy_metrics,
        })

        _, analysis_metrics = run_parameter_set(
            base,
            analysis_params,
            paste_solids_by_county=solids_by_year[year],
            legacy_mode=False,
        )
        analysis_metrics[VINE_OUTPUT] = calculate_vine_biomass(
            base,
            analysis_vine_scenario,
        )
        analysis_rows.append({
            "year": year,
            **analysis_params,
            "vine_scenario": analysis_vine_scenario,
            **analysis_metrics,
        })

    legacy_df = pd.DataFrame(legacy_rows)
    analysis_df = pd.DataFrame(analysis_rows)

    legacy_df.to_csv(
        out / "legacy_baseline_outputs.csv",
        index=False,
    )
    analysis_df.to_csv(
        out / "analysis_reference_outputs.csv",
        index=False,
    )

    # Same sampled parameter set is propagated across all selected years.
    draws = draw_parameter_sets(
        config,
        args.draws,
        args.seed,
    )
    draws.to_csv(
        out / "draw_parameters.csv",
        index=False,
    )

    result_rows = []
    invalid = []

    for draw_row in draws.to_dict(orient="records"):
        draw_id = int(draw_row.pop("draw"))
        params = {
            name: draw_row[name]
            for name in numeric_names
        }
        categorical = {
            name: draw_row[name]
            for name in categorical_names
        }

        vine_scenario = categorical["vine_scenario"]

        for year, base in bases.items():
            _, metrics = run_parameter_set(
                base,
                params,
                paste_solids_by_county=solids_by_year[year],
                legacy_mode=False,
            )
            metrics[VINE_OUTPUT] = calculate_vine_biomass(
                base,
                vine_scenario,
            )

            valid_balance = (
                metrics["max_abs_combined_excess"]
                < args.balance_tolerance
            )

            row = {
                "draw": draw_id,
                "year": year,
                **params,
                **categorical,
                **metrics,
                "balance_valid": bool(valid_balance),
            }
            result_rows.append(row)

            if not valid_balance:
                invalid.append({
                    "draw": draw_id,
                    "year": year,
                    "max_abs_combined_excess": (
                        metrics["max_abs_combined_excess"]
                    ),
                })

    results = pd.DataFrame(result_rows)
    results.to_csv(
        out / "draw_year_outputs.csv",
        index=False,
    )
    pd.DataFrame(invalid).to_csv(
        out / "invalid_balance_draws.csv",
        index=False,
    )

    if invalid:
        raise AssertionError(
            f"{len(invalid)} draw-year runs exceeded balance tolerance; "
            f"inspect {out / 'invalid_balance_draws.csv'} before using summaries."
        )

    uncertainty = summarize_uncertainty(
        results,
        analysis_df,
    )
    uncertainty.to_csv(
        out / "uncertainty_summary.csv",
        index=False,
    )

    sensitivity = spearman_sensitivity(
        results,
        numeric_names,
    )
    sensitivity.to_csv(
        out / "sensitivity_spearman.csv",
        index=False,
    )

    vine_summary = (
        results.groupby(
            ["year", "vine_scenario"],
            as_index=False,
        )[VINE_OUTPUT]
        .agg(
            count="count",
            mean_tons="mean",
            median_tons="median",
            min_tons="min",
            max_tons="max",
        )
    )
    vine_summary.to_csv(
        out / "vine_scenario_summary.csv",
        index=False,
    )

    metadata = {
        "analysis_version": "MC_v2_evidence_informed",
        "draws": args.draws,
        "seed": args.seed,
        "years": args.years,
        "source_downstream": str(source_root),
        "config": str(args.config.resolve()),
        "numeric_active_parameters": numeric_names,
        "categorical_parameters": categorical_names,
        "observed_inputs": [
            "paste_initial_solids_by_county_year"
        ],
        "excluded_parameter": "peeled_initial_solids",
        "balance_tolerance_source_tons": (
            args.balance_tolerance
        ),
        "analysis_reference_vine_scenario": (
            analysis_vine_scenario
        ),
        "notes": [
            "Canonical validated source code is not modified.",
            "PPB routing is fixed to the completed hybrid best-available run.",
            "Paste initial solids are not sampled. They are fixed county-year tonnage-weighted means of paste-routed PTAB Avg_Solids using source_tons.",
            "Finisher loss is sampled from eight equally weighted discrete stakeholder-reported values.",
            "Vine biomass is sampled from four equally weighted alternative formulations.",
            "Vine scenario is categorical and is excluded from Spearman rank-correlation sensitivity.",
            "One sampled parameter set/formulation is applied across all selected years within each draw.",
            "Uncertainty intervals are empirical 2.5th and 97.5th percentiles.",
        ],
    }
    (out / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    print(f"Monte Carlo complete: {out}")
    print(
        f"Draws: {args.draws}; years: {args.years}; "
        f"invalid balance runs: {len(invalid)}"
    )


if __name__ == "__main__":
    main()

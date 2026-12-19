#!/usr/bin/env python3
"""Run BPDB sorting + paste + peeled processing using the original project formulas.

Important provenance:
- Sorting allocation functions are loaded verbatim from the original
  `calc_Sorting/extract_sorting_agseed_and_tslseed_v2.py` via AST extraction.
- Paste calculations import the original `paste_processing_processor.py` unchanged.
- Peeled calculations import the original `peeled_processing_processor.py` unchanged.

This file only orchestrates those functions, supplies year-specific extracted variety-load
snapshots, and writes auditable outputs. It does not redefine the scientific formulas.

With --ppb-config, all years use explicitly selected guide masters and separately
recorded exceptions/defaults. Without that option, legacy behavior is unchanged:
For 2020/2021/2023, PPB values are matched by variety to the audited 2022 PPB assignment
reference. Varieties absent from that reference receive PPB=3.10, matching the manuscript's
legacy missing-PPB assumption. This cross-year mapping remains a model assumption and is
reported explicitly in each run summary.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SORTING_INPUTS = ROOT / "inputs" / "sorting"
ORIGINAL = ROOT / "pipeline" / "downstream_original"
VALID_YEARS = (2020, 2021, 2022, 2023)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_original_sorting_functions():
    """Load only the original pure calculation functions, avoiding OCR-only dependencies."""
    source = ORIGINAL / "sorting" / "extract_sorting_agseed_and_tslseed_v2.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    names = {
        "reorder_columns",
        "compute_paste_peeled_tonnage",
        "calculate_paste_or_peeled_with_pem",
    }
    ns = {"pd": pd, "np": np}
    body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    exec(compile(ast.Module(body=body, type_ignores=[]), str(source), "exec"), ns)
    return source, ns


def import_original_processing_functions():
    paste_dir = ORIGINAL / "paste"
    peeled_dir = ORIGINAL / "peeled"
    sys.path.insert(0, str(paste_dir))
    sys.path.insert(0, str(peeled_dir))
    from paste_processing_processor import calculate_paste_processing
    from peeled_processing_processor import calculate_peeled_processing
    return calculate_paste_processing, calculate_peeled_processing


def build_year_assignments(year: int, ppb_config: Path | None = None) -> tuple[pd.DataFrame, dict]:
    """Create the sorting assignment table without changing original routing equations."""
    if ppb_config is not None:
        from pipeline.ppb_reference import build_assignments
        return build_assignments(ROOT, year, ppb_config)

    reference_path = SORTING_INPUTS / "ppb_assignments_2022_verified.csv"
    reference = pd.read_csv(reference_path)

    if year == 2022:
        assignments = reference.copy()
        assignments["cross_year_ppb_reference"] = False
        assignments["defaulted_missing_reference"] = False
        predefault_load_coverage = 1.0
        defaulted_loads = 0.0
    else:
        variety_path = SORTING_INPUTS / f"varieties_{year}.csv"
        varieties = pd.read_csv(variety_path)
        ref_map = (
            reference[["Variety", "PPB", "PPB_source"]]
            .drop_duplicates(subset=["Variety"], keep="last")
        )
        assignments = varieties.merge(ref_map, on="Variety", how="left")
        total_loads = float(pd.to_numeric(assignments["#Loads"], errors="coerce").fillna(0).sum())
        matched_mask = assignments["PPB"].notna()
        matched_loads = float(pd.to_numeric(assignments.loc[matched_mask, "#Loads"], errors="coerce").fillna(0).sum())
        predefault_load_coverage = matched_loads / total_loads if total_loads else math.nan
        missing = assignments["PPB"].isna()
        defaulted_loads = float(pd.to_numeric(assignments.loc[missing, "#Loads"], errors="coerce").fillna(0).sum())
        assignments["cross_year_ppb_reference"] = matched_mask
        assignments["defaulted_missing_reference"] = missing
        assignments.loc[missing, "PPB"] = 3.10
        assignments.loc[missing, "PPB_source"] = "default_3.10_missing_from_2022_reference"
        assignments["assignment_basis"] = np.where(
            missing,
            "legacy manuscript missing-PPB assumption (3.10)",
            "matched variety to audited 2022 PPB reference",
        )

    assignments["PPB"] = pd.to_numeric(assignments["PPB"], errors="coerce")
    if assignments["PPB"].isna().any():
        missing_vars = assignments.loc[assignments["PPB"].isna(), "Variety"].drop_duplicates().tolist()
        raise ValueError(f"Missing PPB after assignment for {year}: {missing_vars[:20]}")

    assignments["route"] = np.where(assignments["PPB"] < 4, "paste", "peeled")
    meta = {
        "ppb_reference_year": 2022,
        "predefault_load_coverage_pct": 100 * predefault_load_coverage,
        "defaulted_loads": defaulted_loads,
        "default_rule": "PPB=3.10 -> paste for varieties absent from the 2022 audited PPB reference",
    }
    return assignments, meta


def run_year(year: int, washing_csv: Path, out_dir: Path, ppb_config: Path | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    sorting_source, sort = load_original_sorting_functions()
    calculate_paste_processing, calculate_peeled_processing = import_original_processing_functions()

    assignments, assignment_meta = build_year_assignments(year, ppb_config)
    assignments["County"] = assignments["County"].astype(str).str.strip().str.upper()

    washed = pd.read_csv(washing_csv)
    washed["County"] = washed["County"].astype(str).str.strip().str.upper()
    physical_counties = sorted(assignments["County"].dropna().unique())
    washed = washed[washed["County"].isin(physical_counties)].copy()

    if washed["County"].duplicated().any():
        raise ValueError(f"Duplicate county rows in washing input for {year}")
    missing_counties = sorted(set(physical_counties) - set(washed["County"]))
    if missing_counties:
        raise ValueError(f"Sorting counties missing from washing output for {year}: {missing_counties}")

    # Export the actual assignments used by this run in the familiar review format.
    if ppb_config is not None:
        accepted_map = washed.set_index("County")["G - Accepted_Overall"]
        assignments["source_tons"] = (
            assignments["#Loads"] * assignments["County"].map(accepted_map)
            / assignments["county_loads"]
        )
        assignments.to_csv(out_dir / f"ppb_assignments_{year}_FOR_REVIEW.csv", index=False)
    assignments.to_csv(out_dir / "sorting_assignments.csv", index=False)

    x = sort["compute_paste_peeled_tonnage"](assignments.copy(), washed)
    gross = lambda branch: f"Tomatoes + PEM_Tomatoes for {branch}"
    net = lambda branch: f"Tomatoes - (PEM + Soil)_Tomatoes for {branch}"
    for branch in ("Paste", "Peeled"):
        x = sort["calculate_paste_or_peeled_with_pem"](
            x, tons_col=gross(branch), result_col=net(branch)
        )

    split_residual = x[net("Paste")] + x[net("Peeled")] - x["tons_Overall_L - Washed tomatoes (Calculated)"]
    if float(split_residual.abs().max()) > 1e-6:
        raise AssertionError(f"Washed split does not close for {year}")
    x.to_csv(out_dir / "sorting_and_washed_inputs.csv", index=False)

    # The original peeled processor derives a statewide seed ratio from a TOTAL row.
    total_row = {"County": "TOTAL", net("Peeled"): x[net("Peeled")].sum()}
    processed = pd.concat([x, pd.DataFrame([total_row])], ignore_index=True)
    processed, paste_cols = calculate_paste_processing(processed)
    processed, peeled_cols = calculate_peeled_processing(processed)
    processed = processed[processed["County"].ne("TOTAL")].copy()
    processed.to_csv(out_dir / "county_processing_results.csv", index=False)

    paste_terminal = [
        "Pomace_By-product 3.1",
        "Paste_Filling/Packing",
        "TWC_By-product NQ",
    ]
    peeled_terminal = [
        "Damaged Fruit/Unpeeled tomatoes_By-product 4.2",
        "Peels_By-product 4.1",
        "Whole peeled_Canning",
        "Diced Tomatoes_Bulk Diced Packaging",
        "Seeds_By-product 4.3.1",
        "Sorted defects + Slurry_By-product 4.3",
    ]
    terminal = paste_terminal + peeled_terminal

    checks = pd.DataFrame({"County": processed["County"]})
    checks["washed_split_residual"] = (
        processed[net("Paste")] + processed[net("Peeled")]
        - processed["tons_Overall_L - Washed tomatoes (Calculated)"]
    )
    checks["paste_residual"] = processed[net("Paste")] - processed[paste_terminal].sum(axis=1)
    checks["peeled_residual"] = processed[net("Peeled")] - processed[peeled_terminal].sum(axis=1)
    checks["combined_excess"] = (
        processed["K - PEM_Overall"]
        + processed["tons_Soil_BPNQ"]
        + processed[terminal].sum(axis=1)
        - processed["G - Accepted_Overall"]
    )
    checks.to_csv(out_dir / "county_balance_checks.csv", index=False)

    if not np.isfinite(processed[paste_cols + peeled_cols]).all().all():
        raise AssertionError(f"Non-finite processing output for {year}")
    if not (processed[paste_cols + peeled_cols] >= 0).all().all():
        raise AssertionError(f"Negative processing output for {year}")
    if float(checks["combined_excess"].abs().max()) >= 0.061:
        raise AssertionError(f"County mass balance exceeds tolerance for {year}")

    totals = processed[terminal].sum().to_dict()
    statewide = pd.DataFrame(
        [{"year": year, "terminal_stream": k, "source_tons": float(totals[k])} for k in terminal]
    )
    statewide.to_csv(out_dir / "statewide_terminal_outputs.csv", index=False)

    summary = {
        "year": year,
        "status": "provisional downstream: original formulas retained; seed/slurry and whole-product interpretation unresolved",
        "accepted_tons": float(processed["G - Accepted_Overall"].sum()),
        "washed_tons": float(processed["tons_Overall_L - Washed tomatoes (Calculated)"].sum()),
        "gross_paste_tons": float(processed[gross("Paste")].sum()),
        "gross_peeled_tons": float(processed[gross("Peeled")].sum()),
        "net_paste_tons": float(processed[net("Paste")].sum()),
        "net_peeled_tons": float(processed[net("Peeled")].sum()),
        "combined_excess_tons": float(checks["combined_excess"].sum()),
        "max_county_abs_excess_tons": float(checks["combined_excess"].abs().max()),
        "counties": int(len(processed)),
        **assignment_meta,
        "terminal_outputs_source_tons": {k: float(v) for k, v in totals.items()},
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    provenance_files = [
        washing_csv,
        SORTING_INPUTS / f"varieties_{year}.csv",
        SORTING_INPUTS / "ppb_assignments_2022_verified.csv",
        sorting_source,
        ORIGINAL / "paste" / "paste_processing_processor.py",
        ORIGINAL / "peeled" / "peeled_processing_processor.py",
    ]
    if ppb_config is not None:
        provenance_files = [
            p for p in provenance_files
            if p != SORTING_INPUTS / "ppb_assignments_2022_verified.csv"
        ] + [Path(p) for p in assignment_meta["assignment_source_files"]]
        provenance_files.append(ROOT / "pipeline" / "ppb_reference.py")
    provenance_files = list(dict.fromkeys(provenance_files))
    def recorded_path(path):
        return str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
    manifest = {
        "year": year,
        "scientific_formula_code": "copied unchanged from original user-supplied BPDB archive",
        "inputs_and_code_sha256": {recorded_path(p): sha256(p) for p in provenance_files},
        "notes": [
            "Year-specific PTAB variety/load extraction snapshot is used for sorting loads.",
            ("Explicit PPB config used for all years, including 2022; guide matches, exceptions and defaults are reported separately."
             if ppb_config else "Legacy mode: 2022 assignment table reused; lookup coverage includes existing defaults/overrides."),
            "This run retains the existing sorting, paste and peeled equations; it does not establish real-world accuracy.",
            "Manual comparisons are performed separately by validation/validate_manual.py.",
        ],
    }
    (out_dir / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return summary


def latest_washing_csv(year_dir: Path, year: int) -> Path:
    files = sorted(year_dir.glob(f"param_mass_balance_{year}_grading_washing_*.csv"))
    if not files:
        raise FileNotFoundError(f"No washing output found for {year} in {year_dir}")
    return files[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--years", nargs="+", type=int, default=list(VALID_YEARS))
    parser.add_argument("--upstream-run", type=Path, required=True, help="Run folder containing YEAR washing outputs")
    parser.add_argument("--output", type=Path, default=None, help="Downstream result root; defaults to <upstream-run>/downstream")
    parser.add_argument("--ppb-config", type=Path, default=None, help="Explicit guide reference config; omit to retain legacy PPB behavior")
    args = parser.parse_args()

    bad = [y for y in args.years if y not in VALID_YEARS]
    if bad:
        raise SystemExit(f"Unsupported years: {bad}")
    upstream = args.upstream_run.resolve()
    output = args.output.resolve() if args.output else upstream / "downstream"
    output.mkdir(parents=True, exist_ok=True)

    summaries = []
    statewide_frames = []
    for year in args.years:
        washing = latest_washing_csv(upstream / str(year), year)
        summary = run_year(year, washing, output / str(year), args.ppb_config)
        summaries.append(summary)
        statewide_frames.append(pd.read_csv(output / str(year) / "statewide_terminal_outputs.csv"))
        print(
            f"{year}: downstream complete; mass-balance max residual "
            f"{summary['max_county_abs_excess_tons']:.4f} source tons; "
            f"{'guide-resolved' if args.ppb_config else 'legacy lookup'} PPB load coverage {summary['predefault_load_coverage_pct']:.2f}%"
        )

    pd.DataFrame([
        {
            "year": s["year"],
            "accepted_tons": s["accepted_tons"],
            "washed_tons": s["washed_tons"],
            "gross_paste_tons": s["gross_paste_tons"],
            "gross_peeled_tons": s["gross_peeled_tons"],
            "predefault_load_coverage_pct": s["predefault_load_coverage_pct"],
            "defaulted_loads": s["defaulted_loads"],
            "max_county_abs_excess_tons": s["max_county_abs_excess_tons"],
        }
        for s in summaries
    ]).to_csv(output / "all_years_summary.csv", index=False)
    pd.concat(statewide_frames, ignore_index=True).to_csv(output / "all_years_terminal_outputs.csv", index=False)
    print(f"Combined downstream outputs: {output}")


if __name__ == "__main__":
    main()

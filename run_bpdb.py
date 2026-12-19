#!/usr/bin/env python3
"""Run BPDB end-to-end for 2020-2023.

Verified scope: crop -> grading -> washing, with automated-vs-manual agreement.
Downstream scope: sorting -> paste/peeled processing, using the original user-supplied
calculation modules unchanged. Downstream results remain provisional because scientific
assumptions (especially seed/slurry and cross-year PPB mapping) are not fully validated.
Use --upstream-only to stop after washing and validation.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "inputs" / "raw"
MANUAL = ROOT / "inputs" / "reference" / "manual_unverified"
PIPE_CROP = ROOT / "pipeline" / "crop"
PIPE_GRADE = ROOT / "pipeline" / "grading_washing"
RESULTS = ROOT / "results"
VALID_YEARS = (2020, 2021, 2022, 2023)

PPB_SCENARIOS = {
    "shared_2022": ROOT / "config" / "ppb_fixed_2022.json",
    "hybrid_best_available": ROOT / "config" / "ppb_hybrid_best_available.json",
}

MAP = {
    "A - Planted (NASS)": "A - Planted (NASS)_Overall",
    "D - Yield (NASS)": "D - Yield (NASS)_Overall",
    "A- Production (PTAB)": "A - Production (PTAB)_Overall",
    "B - Harvested (Calculated)": "B - Harvested (Calculated)_Overall",
    "C - Unharvested (Calculated)": "C - Unharvested (Calculated)_Overall",
    "Ct - By-product (BP) 1.1- Unharvested (Calculated)": "Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall",
    "F - Rejected": "F - Rejected_Overall",
    "G - Accepted": "G - Accepted_Overall",
    "H- 2.1-Mold (tons)": "Molded tomatoes (tons)_Overall",
    "I - 2.2- Green (tons)": "Green tomatoes (tons)_Overall",
    "J - 2.3 Material Other Tomatoes (tons)": "MOT tomatoes (tons)_Overall",
    "K - PEM": "K - PEM_Overall",
    "PEM %": "PEM%_Overall",
    "Tons tomatoes %": "Tons tomatoes %_Overall",
}


def county_key(x):
    return re.sub(r"\s+", " ", str(x).strip()).upper()


def number(x):
    if pd.isna(x):
        return math.nan
    try:
        return float(str(x).strip().replace(",", ""))
    except ValueError:
        return math.nan


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(x).strip() for x in df.columns]
    df = df.rename(columns={df.columns[0]: "County"})
    df = df.loc[df["County"].notna() & df["County"].astype(str).str.strip().ne("")].copy()
    df["County"] = df["County"].map(county_key)
    if df["County"].duplicated().any():
        raise ValueError(f"Duplicate county keys: {df.loc[df['County'].duplicated(), 'County'].tolist()}")
    return df.set_index("County")


def find_nass(year: int) -> Path:
    folder = RAW / str(year)
    nass_year = year + 1
    candidates = sorted(folder.glob(f"*{nass_year}*ptom*_rev.pdf"))
    if not candidates:
        candidates = sorted(folder.glob(f"*{nass_year}*ptom*.pdf"))
    if not candidates:
        raise FileNotFoundError(f"No NASS processing tomato PDF found in {folder} for report year {nass_year}")
    return candidates[0]


def ptab_pdf(year: int) -> Path:
    p = RAW / str(year) / f"FINAL{str(year)[-2:]}.pdf"
    if not p.exists():
        raise FileNotFoundError(p)
    return p


def run_command(cmd, cwd: Path, log_path: Path):
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    with log_path.open("w", encoding="utf-8") as log:
        proc = subprocess.run(cmd, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, env=env)
    if proc.returncode:
        raise RuntimeError(f"Command failed ({proc.returncode}). See {log_path}")


def latest_washing_csv(run_dir: Path, year: int) -> Path:
    files = sorted(run_dir.glob(f"param_mass_balance_{year}_grading_washing_*.csv"))
    if not files:
        raise FileNotFoundError(f"No washing output for {year} in {run_dir}")
    return files[-1]


def compare_stage(manual_path: Path, auto_path: Path, year: int, stage: str):
    manual = prepare(pd.read_csv(manual_path))
    auto = prepare(pd.read_csv(auto_path))
    rows = []
    for col in manual.columns:
        if col not in MAP:
            raise ValueError(f"Unmapped manual column: {col}")
        target = MAP[col]
        if target not in auto.columns:
            raise ValueError(f"Missing automated column {target}")
        for county in sorted(set(manual.index) | set(auto.index)):
            a = number(auto.at[county, target]) if county in auto.index else math.nan
            b = number(manual.at[county, col]) if county in manual.index else math.nan
            both = math.isfinite(a) and math.isfinite(b)
            if not both:
                status = "manual_missing" if not math.isfinite(b) else "automated_missing"
            elif b == 0:
                status = "manual_zero"
            else:
                status = "relative_comparable"
            row_type = "total" if county == "TOTAL" else "aggregate" if county == "OTHER COUNTIES" else "county"
            rows.append({
                "year": year,
                "stage": stage,
                "county": county,
                "row_type": row_type,
                "metric": col,
                "automated_column": target,
                "manual": b,
                "automated": a,
                "status": status,
                "absolute_error": abs(a-b) if both else math.nan,
                "relative_error": abs(a-b)/abs(b) if both and b != 0 else math.nan,
                "zero_exact_match": bool(a == 0) if both and b == 0 else None,
            })
    return rows


def summarize(frame: pd.DataFrame):
    stage_rows = []
    for (year, stage), g in frame.query("row_type == 'county'").groupby(["year", "stage"]):
        rel = g[g.status == "relative_comparable"]
        zeros = g[g.status == "manual_zero"]
        n = len(rel)
        k = int((rel.relative_error <= 0.05).sum())
        zero_n = len(zeros)
        zero_k = int(zeros.zero_exact_match.eq(True).sum())
        stage_rows.append({
            "year": int(year),
            "stage": stage,
            "nonzero_comparable_cells": n,
            "within_5pct_cells": k,
            "agreement_within_5pct_nonzero_pct": 100*k/n if n else math.nan,
            "manual_zero_pairs": zero_n,
            "zero_exact_matches": zero_k,
            "agreement_within_5pct_including_exact_zeros_pct": 100*(k+zero_k)/(n+zero_n) if n+zero_n else math.nan,
        })

    overall_rows = []
    for year, g in frame.query("row_type == 'county'").groupby("year"):
        rel = g[g.status == "relative_comparable"]
        zeros = g[g.status == "manual_zero"]
        n = len(rel)
        k = int((rel.relative_error <= 0.05).sum())
        zero_n = len(zeros)
        zero_k = int(zeros.zero_exact_match.eq(True).sum())
        overall_rows.append({
            "year": int(year),
            "validated_stages": "crop+grading",
            "nonzero_comparable_cells": n,
            "within_5pct_cells": k,
            "overall_agreement_within_5pct_nonzero_pct": 100*k/n if n else math.nan,
            "manual_zero_pairs": zero_n,
            "zero_exact_matches": zero_k,
            "overall_agreement_within_5pct_including_exact_zeros_pct": 100*(k+zero_k)/(n+zero_n) if n+zero_n else math.nan,
        })
    return pd.DataFrame(stage_rows), pd.DataFrame(overall_rows)


def validate(run_root: Path, years, validation_dir: Path):
    validation_dir.mkdir(parents=True, exist_ok=True)
    cells = []
    for year in years:
        auto_path = latest_washing_csv(run_root / str(year), year)
        for stage, prefix in (("crop", "1Crop"), ("grading", "2Grading")):
            cells.extend(compare_stage(MANUAL / f"{prefix}-{year}.csv", auto_path, year, stage))
    frame = pd.DataFrame(cells)
    frame.to_csv(validation_dir / "cell_comparisons.csv", index=False)
    stage_summary, overall_summary = summarize(frame)
    stage_summary.to_csv(validation_dir / "stage_agreement.csv", index=False)
    overall_summary.to_csv(validation_dir / "overall_agreement.csv", index=False)
    return stage_summary, overall_summary


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=(
            "PPB scenarios: shared_2022 = use the complete 2022 PPB reference for every model year; "
            "hybrid_best_available = use same-year guide evidence first, then the 2022 master, then "
            "documented exception/default logic."
        ),
    )
    parser.add_argument("--years", nargs="+", type=int, default=list(VALID_YEARS), help="Years to run (2020-2023)")
    parser.add_argument("--run-name", default=None, help="Result folder name; default is timestamped")
    parser.add_argument(
        "--ppb-scenario",
        choices=tuple(PPB_SCENARIOS),
        default="hybrid_best_available",
        help="PPB reference policy. Default: hybrid_best_available",
    )
    parser.add_argument(
        "--reuse-upstream",
        type=Path,
        default=None,
        help=(
            "Reuse an existing crop/grading/washing result folder and rerun only PPB-dependent "
            "sorting/processing plus validation into a fresh result folder."
        ),
    )
    parser.add_argument("--validate-only", action="store_true", help="Skip calculations and validate an existing result folder")
    parser.add_argument("--existing-run", type=Path, default=None, help="Run folder for --validate-only")
    parser.add_argument("--upstream-only", action="store_true", help="Stop after crop/grading/washing + upstream agreement validation")
    parser.add_argument(
        "--skip-full-validation",
        action="store_true",
        help="Skip full automated-vs-manual validation after downstream processing",
    )
    parser.add_argument(
        "--validation-scope",
        choices=("full", "upstream", "downstream", "legacy"),
        default="full",
        help="Comparison scope. Default: full",
    )
    # Backward-compatible advanced options. They are intentionally hidden from normal help.
    parser.add_argument("--ppb-config", type=Path, default=None, help=argparse.SUPPRESS)
    parser.add_argument("--legacy-ppb", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    years = list(dict.fromkeys(args.years))
    bad = [y for y in years if y not in VALID_YEARS]
    if bad:
        raise SystemExit(f"Unsupported years: {bad}; validated source mappings exist only for 2020-2023")
    if args.validate_only and args.reuse_upstream is not None:
        parser.error("--validate-only and --reuse-upstream cannot be used together")

    if args.legacy_ppb:
        ppb_config = None
        ppb_scenario = "legacy_assignment_table"
    elif args.ppb_config is not None:
        ppb_config = args.ppb_config.resolve()
        ppb_scenario = f"custom:{ppb_config.name}"
    else:
        ppb_config = PPB_SCENARIOS[args.ppb_scenario].resolve()
        ppb_scenario = args.ppb_scenario

    if ppb_config is not None and not ppb_config.is_file():
        raise SystemExit(f"PPB config not found: {ppb_config}")

    if args.validate_only:
        if args.existing_run is None:
            raise SystemExit("--validate-only requires --existing-run")
        run_root = args.existing_run.resolve()
        upstream_root = run_root
        validation_dir = run_root.parent / f"{run_root.name}_validation"
    else:
        run_name = args.run_name or dt.datetime.now().strftime("run_%Y%m%d_%H%M%S")
        run_root = RESULTS / run_name
        if run_root.exists():
            raise SystemExit(f"Result folder already exists: {run_root}. Choose another --run-name.")
        run_root.mkdir(parents=True)

        if args.reuse_upstream is not None:
            upstream_root = args.reuse_upstream.resolve()
            for year in years:
                latest_washing_csv(upstream_root / str(year), year)
            manifest = {
                "scope": "reuse existing crop/grading/washing; rerun PPB-dependent downstream and validation",
                "years": years,
                "status": "reusing_upstream",
                "upstream_source": str(upstream_root),
                "ppb_scenario": ppb_scenario,
                "ppb_config": str(ppb_config) if ppb_config else None,
            }
            (run_root / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        else:
            upstream_root = run_root
            manifest = {
                "scope": "crop -> grading -> washing -> PPB routing -> processing -> validation",
                "years": years,
                "stages": [],
                "status": "running",
                "ppb_scenario": ppb_scenario,
                "ppb_config": str(ppb_config) if ppb_config else None,
            }
            for year in years:
                year_dir = run_root / str(year)
                year_dir.mkdir()
                ptab = ptab_pdf(year)
                nass = find_nass(year)

                crop_cmd = [sys.executable, str(PIPE_CROP / "run_mass_balance_v4.py"), "--year", str(year), "--nass-pdf", str(nass), "--ptab-pdf", str(ptab), "--output-folder", str(year_dir)]
                run_command(crop_cmd, PIPE_CROP, year_dir / "crop.log")
                manifest["stages"].append({"year": year, "stage": "crop", "exit_code": 0})
                print(f"{year}: crop completed")

                grading_cmd = [sys.executable, str(PIPE_GRADE / "run_grading.py"), "--year", str(year), "--ptab-csv", str(year_dir / f"extract_PTAB_{year}.csv"), "--ptab-pdf", str(ptab), "--output-folder", str(year_dir)]
                run_command(grading_cmd, PIPE_GRADE, year_dir / "grading.log")
                manifest["stages"].append({"year": year, "stage": "grading", "exit_code": 0})
                print(f"{year}: grading completed")

                washing_cmd = [sys.executable, str(PIPE_GRADE / "run_washing_v2.py"), "--year", str(year), "--output-folder", str(year_dir)]
                run_command(washing_cmd, PIPE_GRADE, year_dir / "washing.log")
                manifest["stages"].append({"year": year, "stage": "washing", "exit_code": 0})
                print(f"{year}: washing completed")

            manifest["status"] = "completed_upstream"
            manifest["outputs"] = [
                {"path": str(p.relative_to(run_root)), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in run_root.rglob("*.csv")
            ]
            (run_root / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        validation_dir = run_root / "validation"

    # Upstream implementation-agreement summary uses the upstream calculation source,
    # whether it was created in this run or explicitly reused.
    stage_summary, overall_summary = validate(upstream_root, years, validation_dir)

    print(f"\nPPB scenario: {ppb_scenario}")
    if ppb_config is not None:
        print(f"PPB config: {ppb_config.relative_to(ROOT) if ppb_config.is_relative_to(ROOT) else ppb_config}")
    print("\nUpstream stage agreement (county-level nonzero manual cells, <=5% relative error):")
    print(stage_summary[["year", "stage", "within_5pct_cells", "nonzero_comparable_cells", "agreement_within_5pct_nonzero_pct"]].to_string(index=False))
    print("\nUpstream overall agreement by year (crop + grading pooled):")
    print(overall_summary[["year", "within_5pct_cells", "nonzero_comparable_cells", "overall_agreement_within_5pct_nonzero_pct"]].to_string(index=False))
    print(f"\nValidation files: {validation_dir}")
    print("Note: these are automated-vs-manual agreement diagnostics, not independent real-world model accuracy.")

    if not args.upstream_only and not args.validate_only:
        downstream_dir = run_root / "downstream"
        downstream_cmd = [
            sys.executable, str(ROOT / "run_downstream.py"),
            "--upstream-run", str(upstream_root),
            "--output", str(downstream_dir),
            "--years", *[str(y) for y in years],
        ]
        if ppb_config is not None:
            downstream_cmd.extend(["--ppb-config", str(ppb_config)])
        downstream_log = run_root / "downstream.log"
        run_command(downstream_cmd, ROOT, downstream_log)
        print(f"\nSorting + processing completed for {years}.")
        print(f"Downstream results: {downstream_dir}")

        if not args.skip_full_validation:
            print("\nRunning automated-vs-manual comparison with explicit scope...")
            for year in years:
                reference = ROOT / "inputs" / "reference" / "manual_model" / str(year) / "extracted" / f"manual_{year}_reference.csv"
                if not reference.exists():
                    print(f"{year}: extracted manual reference not found; validation skipped: {reference}")
                    continue

                full_val = run_root / "validation" / str(year)
                validate_cmd = [
                    sys.executable, str(ROOT / "validation" / "validate_manual.py"),
                    "--year", str(year),
                    "--reference", str(reference),
                    "--upstream-run", str(upstream_root),
                    "--downstream-run", str(downstream_dir),
                    "--output", str(full_val),
                    "--scope", args.validation_scope,
                ]
                validation_log = run_root / f"manual_{year}_validation.log"
                run_command(validate_cmd, ROOT, validation_log)

                summary_path = full_val / "overall_summary.json"
                if summary_path.exists():
                    full_summary = json.loads(summary_path.read_text(encoding="utf-8"))
                    scope = full_summary.get("validation_scope", "unknown")
                    validated_stages = full_summary.get("validated_stages", [])
                    label = (
                        "Full-pipeline automated-vs-manual comparison" if scope == "full_pipeline"
                        else "Upstream automated-vs-manual validation" if scope == "upstream_only"
                        else "Diagnostic automated-vs-manual comparison"
                    )
                    print(f"\n{year} {label}:")
                    print(f"  Compared stages: {', '.join(validated_stages)}")
                    for threshold in (1, 2, 5, 10):
                        agreement = full_summary[f"agreement_within_{threshold}pct_nonzero_pct"]
                        passed = full_summary[f"within_{threshold}pct_cells"]
                        total = full_summary["nonzero_comparable_cells"]
                        print(f"  <= {threshold}%: {agreement:.2f}% ({passed}/{total})")
                    print(f"  Median absolute relative error: {full_summary['median_absolute_relative_error_pct']:.3f}%")
                    print(f"  95th percentile absolute relative error: {full_summary['p95_absolute_relative_error_pct']:.3f}%")
                    print(f"  Scope note: {full_summary['scope']}")
                    print(f"  Validation files: {full_val}")

        # Final manifest records exactly which scenario and upstream source produced this run.
        manifest_path = run_root / "run_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        manifest.update({
            "status": "completed",
            "ppb_scenario": ppb_scenario,
            "ppb_config": str(ppb_config) if ppb_config else None,
            "upstream_source": str(upstream_root),
            "downstream_output": str(downstream_dir),
            "validation_scope": args.validation_scope,
        })
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

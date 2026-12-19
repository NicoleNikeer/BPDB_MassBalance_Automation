#!/usr/bin/env python3
"""Verify that MC-v2 parameterized code can reproduce canonical legacy outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from run_monte_carlo import load_year_inputs, run_parameter_set

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEFAULT_SOURCE = ROOT / "results" / "run_20261015_221031" / "downstream"
YEARS = (2020, 2021, 2022, 2023)

# Legacy paste initial solids (5%) is supplied internally by run_parameter_set
# when legacy_mode=True; it is intentionally not an MC-v2 active parameter.
# Read baseline coefficients from the same configuration used by the MC runner.
# This baseline matches the selected deterministic pipeline, not the sampling mode.


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--source-downstream",
        type=Path,
        default=DEFAULT_SOURCE,
    )
    p.add_argument(
        "--years",
        nargs="+",
        type=int,
        default=list(YEARS),
    )
    p.add_argument("--atol", type=float, default=1e-9)
    args = p.parse_args()

    config = json.loads((HERE / "parameters.json").read_text(encoding="utf-8"))
    from run_monte_carlo import numeric_parameter_set_from_config
    baseline = numeric_parameter_set_from_config(config, "legacy")

    failures = []
    for year in args.years:
        base = load_year_inputs(args.source_downstream, year)
        reproduced, _ = run_parameter_set(
            base,
            baseline,
            legacy_mode=True,
        )
        canonical = pd.read_csv(
            args.source_downstream
            / str(year)
            / "county_processing_results.csv"
        )

        common = [
            c for c in reproduced.columns
            if c in canonical.columns
        ]
        numeric = [
            c for c in common
            if pd.api.types.is_numeric_dtype(reproduced[c])
            and pd.api.types.is_numeric_dtype(canonical[c])
        ]

        a = reproduced.set_index("County")[numeric].sort_index()
        b = canonical.set_index("County")[numeric].sort_index()
        a, b = a.align(b, join="inner", axis=0)

        diff = (a - b).abs()
        max_diff = (
            float(np.nanmax(diff.to_numpy()))
            if diff.size
            else 0.0
        )

        print(
            f"{year}: max absolute numeric difference = "
            f"{max_diff:.12g}"
        )
        if max_diff > args.atol:
            failures.append((year, max_diff))

    if failures:
        raise SystemExit(
            f"Baseline reproduction FAILED: {failures}"
        )

    print(
        "Baseline reproduction PASSED for all selected years."
    )


if __name__ == "__main__":
    main()

"""Parameterized copies of the BPDB downstream processing equations.

These functions reproduce the equations in:
  pipeline/downstream_original/paste/paste_processing_processor.py
  pipeline/downstream_original/peeled/peeled_processing_processor.py

The validated canonical source files are NOT modified.

MC v2 changes:
- Paste initial solids are supplied as fixed county-year values derived from
  paste-routed PTAB variety Avg_Solids, tonnage-weighted by source_tons.
- Final paste solids, finisher loss, peeling loss, and seed share remain
  parameterized downstream uncertainty drivers.
- Legacy 5% paste initial solids can still be used explicitly for exact
  canonical baseline-reproduction testing.
"""
from __future__ import annotations

import pandas as pd


def calculate_paste_processing_parameterized(
    df: pd.DataFrame,
    *,
    paste_initial_solids_by_county: dict[str, float] | None = None,
    legacy_paste_initial_solids: float = 0.05,
    final_paste_solids: float = 0.30,
    pomace_finisher_loss: float = 0.015,
    round_digits: int = 2,
):
    """Run the canonical paste equations with MC-v2 parameterization.

    Decimal fractions are used, e.g. 0.05 means 5%.

    Paste initial solids:
      - analysis mode: fixed county-specific values are passed through
        ``paste_initial_solids_by_county``;
      - legacy-reproduction mode: pass ``None`` and the original fixed
        ``legacy_paste_initial_solids`` (default 0.05) is used.

    Canonical relationships retained:
      juice = pulp * (1 - pomace_finisher_loss)
      juice_solids = juice * paste_initial_solids
      paste = juice_solids / final_paste_solids
      TWC = juice - paste
      pomace = pulp - juice
    """
    if not 0 <= pomace_finisher_loss < 1:
        raise ValueError("pomace_finisher_loss must be in [0, 1)")
    if not 0 < legacy_paste_initial_solids < 1:
        raise ValueError("legacy_paste_initial_solids must be in (0, 1)")
    if not 0 < final_paste_solids < 1:
        raise ValueError("final_paste_solids must be in (0, 1)")

    df = df.copy()
    county_key = df["County"].astype(str).str.upper()
    mask = county_key != "OTHER COUNTIES"

    df["Pulp_Break"] = df["Tomatoes - (PEM + Soil)_Tomatoes for Paste"]
    df["Juice_Juice Extraction (Finisher)"] = (
        df["Pulp_Break"] * (1 - pomace_finisher_loss)
    )

    if paste_initial_solids_by_county is None:
        # Exact legacy behavior for baseline reproduction.
        df.loc[mask, "Solids_Juice Extraction (Finisher)"] = (
            legacy_paste_initial_solids
        )
    else:
        solids_map = {
            str(k).upper(): float(v)
            for k, v in paste_initial_solids_by_county.items()
        }
        df.loc[mask, "Solids_Juice Extraction (Finisher)"] = (
            county_key[mask].map(solids_map)
        )

        missing = df.loc[
            mask
            & df["Pulp_Break"].fillna(0).gt(0)
            & df["Solids_Juice Extraction (Finisher)"].isna(),
            "County",
        ].tolist()
        if missing:
            raise ValueError(
                "Missing county-specific paste initial solids for counties "
                f"with positive paste tonnage: {missing}"
            )

    active_solids = df.loc[
        mask & df["Pulp_Break"].fillna(0).gt(0),
        "Solids_Juice Extraction (Finisher)",
    ]
    if active_solids.notna().any():
        if ((active_solids <= 0) | (active_solids >= 1)).any():
            raise ValueError("All paste initial solids must be in (0, 1)")
        if (active_solids >= final_paste_solids).any():
            raise ValueError(
                "final_paste_solids must exceed all county-specific "
                "paste initial solids"
            )

    df["Juice*Solids_Juice Extraction (Finisher)"] = (
        df["Juice_Juice Extraction (Finisher)"]
        * df["Solids_Juice Extraction (Finisher)"]
    )

    df["Pomace_By-product 3.1"] = (
        df["Pulp_Break"] - df["Juice_Juice Extraction (Finisher)"]
    )
    df.loc[mask, "Solid Content_Evaporation"] = final_paste_solids
    df["Paste_Evaporation"] = (
        df["Juice*Solids_Juice Extraction (Finisher)"]
        / df["Solid Content_Evaporation"]
    )
    df["TWC_By-product NQ"] = (
        df["Juice_Juice Extraction (Finisher)"] - df["Paste_Evaporation"]
    )
    df["Cooled Paste_Flash Cooling"] = df["Paste_Evaporation"]
    df["Paste_Filling/Packing"] = df["Cooled Paste_Flash Cooling"]

    new_columns = [
        "Pulp_Break",
        "Juice_Juice Extraction (Finisher)",
        "Solids_Juice Extraction (Finisher)",
        "Juice*Solids_Juice Extraction (Finisher)",
        "Pomace_By-product 3.1",
        "Paste_Evaporation",
        "Solid Content_Evaporation",
        "TWC_By-product NQ",
        "Cooled Paste_Flash Cooling",
        "Paste_Filling/Packing",
    ]

    # Preserve canonical rounding behavior.
    df[new_columns] = df[new_columns].round(round_digits)
    return df, new_columns


def calculate_peeled_processing_parameterized(
    df: pd.DataFrame,
    *,
    peeling_loss: float = 0.30,
    seed_share_in_peel_seed: float = 0.35,
    tomatoes_col: str = "Tomatoes - (PEM + Soil)_Tomatoes for Peeled",
    county_col: str = "County",
    round_digits: int = 2,
):
    """Run the canonical peeled equations with two coefficients parameterized.

    ``seed_share_in_peel_seed`` parameterizes the canonical 65:35 peel:seed
    relationship using seed share only. Peel share is always ``1 - seed_share``.

    Peeled initial solids/Brix remains absent because the current canonical
    peeled equations do not use a solids variable or calculate peeled-route TWC.
    """
    if not 0 <= peeling_loss < 1:
        raise ValueError("peeling_loss must be in [0, 1)")
    if not 0 < seed_share_in_peel_seed < 1:
        raise ValueError("seed_share_in_peel_seed must be in (0, 1)")

    df = df.copy()
    mask = df[county_col].str.upper() != "OTHER COUNTIES"

    df.loc[mask, "Tomatoes_Peeling"] = df.loc[mask, tomatoes_col]
    df.loc[mask, "Damaged Fruit/Unpeeled tomatoes_By-product 4.2"] = (
        df.loc[mask, "Tomatoes_Peeling"] * peeling_loss
    )
    df.loc[mask, "Peeled Tomatoes_Sorting"] = (
        df.loc[mask, "Tomatoes_Peeling"]
        - df.loc[mask, "Damaged Fruit/Unpeeled tomatoes_By-product 4.2"]
    )

    # Fixed first-run coefficients.
    df.loc[mask, "Peels_By-product 4.1"] = (
        df.loc[mask, "Peeled Tomatoes_Sorting"] * 0.03
    )
    df.loc[mask, "Whole peeled_Canning"] = (
        df.loc[mask, "Peeled Tomatoes_Sorting"] * 0.005
    )
    df.loc[mask, "Peeled Tomatoes + BP4.3 & 4.3.1"] = (
        df.loc[mask, "Peeled Tomatoes_Sorting"]
        - df.loc[mask, "Peels_By-product 4.1"]
        - df.loc[mask, "Whole peeled_Canning"]
    )
    df.loc[mask, "Diced Tomatoes_Sorting"] = (
        df.loc[mask, "Peeled Tomatoes + BP4.3 & 4.3.1"] * 0.54
    )

    total_mask = df[county_col].str.upper() == "TOTAL"
    peels_total = df.loc[total_mask, "Peels_By-product 4.1"].values[0]
    tomatoes_peeling_total = df.loc[total_mask, "Tomatoes_Peeling"].values[0]

    peel_share = 1.0 - seed_share_in_peel_seed
    if tomatoes_peeling_total == 0:
        ratio = 0.0
    else:
        seed_to_peel = seed_share_in_peel_seed / peel_share
        ratio = (seed_to_peel * peels_total) / tomatoes_peeling_total

    intermediate = df.loc[mask, "Peeled Tomatoes + BP4.3 & 4.3.1"] * 0.46
    df.loc[mask, "Seeds_By-product 4.3.1"] = intermediate * ratio
    df.loc[mask, "Sorted defects + Slurry_By-product 4.3"] = (
        intermediate - df.loc[mask, "Seeds_By-product 4.3.1"]
    )

    df.loc[mask, "Diced Tomatoes_Pasteurization"] = (
        df.loc[mask, "Diced Tomatoes_Sorting"]
    )
    df.loc[mask, "Diced Tomatoes_Cooling"] = (
        df.loc[mask, "Diced Tomatoes_Pasteurization"]
    )
    df.loc[mask, "Diced Tomatoes_Bulk Diced Packaging"] = (
        df.loc[mask, "Diced Tomatoes_Cooling"]
    )

    new_columns = [
        "Tomatoes_Peeling",
        "Damaged Fruit/Unpeeled tomatoes_By-product 4.2",
        "Peeled Tomatoes_Sorting",
        "Peels_By-product 4.1",
        "Whole peeled_Canning",
        "Peeled Tomatoes + BP4.3 & 4.3.1",
        "Diced Tomatoes_Sorting",
        "Sorted defects + Slurry_By-product 4.3",
        "Seeds_By-product 4.3.1",
        "Diced Tomatoes_Pasteurization",
        "Diced Tomatoes_Cooling",
        "Diced Tomatoes_Bulk Diced Packaging",
    ]

    df.loc[mask, new_columns] = df.loc[mask, new_columns].round(round_digits)
    return df, new_columns

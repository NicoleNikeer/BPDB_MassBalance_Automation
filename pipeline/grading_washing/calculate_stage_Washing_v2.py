# calculate_stage_Washing.py

import pandas as pd
import numpy as np


def calculate_pem_columns(df):
    for col in [
        "Molded tomatoes (tons)_Overall",
        "Green tomatoes (tons)_Overall",
        "MOT tomatoes (tons)_Overall",
        "G - Accepted_Overall"
    ]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["K - PEM_Overall"] = (
        df["Molded tomatoes (tons)_Overall"]
        + df["Green tomatoes (tons)_Overall"]
        + 0.5 * df["MOT tomatoes (tons)_Overall"]
    ).round(2)

    df["PEM%_Overall"] = (
        df["K - PEM_Overall"] * 100 / df["G - Accepted_Overall"]
    ).round(2)

    df["PEM%_Overall"] = df["PEM%_Overall"].replace([np.inf, -np.inf], np.nan)
    return df


def append_soil_and_washed_columns(df, soil=0.01):
    df = df.copy()
    for col in ["MOT tomatoes (tons)_Overall", "PEM%_Overall", "G - Accepted_Overall"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["tons_Soil_BPNQ"] = (
        ( df["G - Accepted_Overall"] - df["K - PEM_Overall"] ) * soil
        + 0.5 * df["MOT tomatoes (tons)_Overall"]
    ).round(2)

    df["%_Soil_BPNQ"] = (
        df["tons_Soil_BPNQ"] * 100 / df["G - Accepted_Overall"]
    ).round(2)

    # Conserve mass directly. Rounded display percentages must not determine
    # physical tonnage, and missing losses must not silently become zero.
    df["Tons tomatoes %_Overall"] = (
        100 - ( df["PEM%_Overall"] + df["%_Soil_BPNQ"] )
    ).round(2)
    df["tons_Overall_L - Washed tomatoes (Calculated)"] = (
        df["G - Accepted_Overall"] - df["K - PEM_Overall"] - df["tons_Soil_BPNQ"]
    ).round(2)

    return df


def move_columns_before(df, cols_to_move, before_col):
    cols = df.columns.tolist()
    base_idx = cols.index(before_col)
    for col in reversed(cols_to_move):
        if col in cols:
            cols.remove(col)
            cols.insert(base_idx, col)
    return df[cols]

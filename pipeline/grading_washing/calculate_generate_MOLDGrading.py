# calculate_generate_MOLDGrading.py

import pandas as pd

# 1-indexed PTAB page numbers from user table; convert to 0-index for pdfplumber
_GRADING_PAGE_MAP = {
    2020: {"mold": 15, "green": 16, "mot": 17},
    2021: {"mold": 14, "green": 15, "mot": 16},
    2022: {"mold": 15, "green": 16, "mot": 17},
    2023: {"mold": 15, "green": 16, "mot": 17},
}

def _get_grading_page(year, kind, default_idx):
    try:
        return _GRADING_PAGE_MAP[int(year)][kind]
    except Exception:
        return default_idx

from grading_processor import (
    extract_ytd_table,
)


# TODO: might be better to make it generalizeable for GREEN and MOT as well
def append_grade8_columns(df_summary, df_mold_percentage, total_tonnage, total_loads):
    """
    Appends grading percentage and frequency columns to df_summary using Grade_8%.

    Parameters:
        df_summary (pd.DataFrame): Summary table with '#Loads Accepted'.
        df_mold_percentage (pd.DataFrame): Table containing 'County' and 'Grade_8%' columns.
        total_tonnage (float): Total tonnage (accepted + rejected).
        total_loads (int): Total number of loads (accepted + rejected).

    Returns:
        pd.DataFrame: df_summary with added grading columns.
    """
    # Copy Grade_8% column to avoid modifying original
    df_mold_column = df_mold_percentage[["County", "Grade_8%"]].copy()

    # Merge Grade_8% into df_summary on 'County'
    df_merged = pd.merge(
        df_summary,
        df_mold_column,
        on="County",
        how="left"  # keep all df_summary rows
    )

    # Rename the column
    df_merged.rename(columns={"Grade_8%": "Cumulative %_Grading 8%"}, inplace=True)

    # Ensure numeric types
    df_merged["#Loads Accepted"] = df_merged["#Loads Accepted"].replace(",", "", regex=True).astype(float)
    df_merged["Cumulative %_Grading 8%"] = pd.to_numeric(df_merged["Cumulative %_Grading 8%"], errors='coerce')

    # -- Column F --
    # Calculate cumulative frequency in loads
    df_merged["Cumulative of frequency (Loads)_Grading 8%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading 8%"] / 100
    ).round(0).astype("Int64")  # Int64 allows for nulls (e.g., NaN from 'CURRENT WEEK' row)

    # -- Column G -- 
    # Tons per load
    tons_per_load_all = total_tonnage / total_loads
    # Calculate cumulative frequency in tons
    df_merged["Cumulative of frequency (tons)_Grading 8%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading 8%"] * tons_per_load_all
    ).round(0).astype("Int64")  # Keep as integer and allow NaNs

    # -- Column H: Cumulative %_Grading >8%
    df_merged["Cumulative %_Grading > 8%"] = (
        100 - df_merged["Cumulative %_Grading 8%"]
    ).round(2)

    # -- Column I: Cumulative of frequency (Loads)_Grading >8%
    df_merged["Cumulative of frequency (Loads)_Grading > 8%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading > 8%"] / 100
    ).round(0).astype("Int64")

    # -- Column J: Cumulative of frequency (tons)_Grading >8%
    df_merged["Cumulative of frequency (tons)_Grading > 8%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading > 8%"] * tons_per_load_all
    ).round(0).astype("Int64")

    return df_merged


# TODO: might be better to make it generalizeable for GREEN and MOT as well. [notice] for GREEN and MOT it is not 15
# ***QUESTION***: how to define the [15]?
def append_mold_level_loads(df_summary_with_grade8, mold_levels):
    """
    Appends load estimates for each mold level (e.g., <= 8.5%, <= 9%, etc.)
    based on 'Cumulative of frequency (tons)_Grading > 8%' column.

    Parameters:
        df_summary_with_grade8 (pd.DataFrame): Must include column 'Cumulative of frequency (tons)_Grading > 8%'.
        mold_levels (list of float or str): Mold % levels to evaluate (e.g., [8.5, 9, 9.5]).

    Returns:
        pd.DataFrame: Input DataFrame with new columns added for each mold level.
    """
    for level in mold_levels:
        col_name = f"Grading <= {level}% (Loads)"

        df_summary_with_grade8[col_name] = (
            (df_summary_with_grade8["Cumulative of frequency (tons)_Grading > 8%"] / 15) * float(level) / 100
        ).round(0).astype("Int64")

    return df_summary_with_grade8


# TODO: might be better to make it generalizeable for GREEN and MOT as well. OR is it already generalizable (since we are defining mold_levels generally first)?
def append_molded_tomatoes_sum(df_summary_with_grade8, mold_levels):
    """
    Sums mold grading columns (Grading <= X% (Loads)) to compute 'Molded tomatoes (tons)' column.

    Parameters:
        df_summary_with_grade8 (pd.DataFrame): DataFrame that includes mold level grading columns.

    Returns:
        pd.DataFrame: Updated DataFrame with 'Molded tomatoes (tons)' column added.
    """
    columns_to_sum = [f"Grading <= {x}% (Loads)" for x in mold_levels]

    # Ensure all columns are numeric
    for col in columns_to_sum:
        df_summary_with_grade8[col] = pd.to_numeric(df_summary_with_grade8[col], errors='coerce')

    # Row-wise sum across selected columns
    df_summary_with_grade8["Molded tomatoes (tons)"] = (
        df_summary_with_grade8[columns_to_sum].sum(axis=1)
    ).round(0).astype("Int64")

    return df_summary_with_grade8


def generate_mold_grading(df_summary, pdf_path, total_tonnage, total_loads, year=None):
    """
    Generates MOLD grading results from raw PTAB data.

    Parameters:
        df_ptab_raw (pd.DataFrame): Raw PTAB data extracted from CSV or PDF.

    Returns:
        pd.DataFrame: MOLD grading results with Z and Molded_%.
    """
    # Step 1: Summarize by county
    # TODO: adjust this so it's working for all years (might not be page 16)
    page_idx = _get_grading_page(year, "mold", default_idx=15)  # default page 16 (index 15)
    df_mold_percentage = extract_ytd_table(pdf_path, page_number=page_idx)
    print("df_mold_percentage: ")
    print(df_mold_percentage)

    # Step 2: Merge and calculate the 8% columns
    # TODO: adjust this so it's working for all years (might not be 8%)
    df_summary_with_grade8 = append_grade8_columns(
    df_summary=df_summary,
    df_mold_percentage=df_mold_percentage,
    total_tonnage=total_tonnage,
    total_loads=total_loads
)

    # Step 3: Merge with original PTAB % columns (assumes columns like "8.5%", ..., "16%" exist)
    # Mold thresholds as float (column names in df_mold_percentage are float, not strings)
    # TODO: might need a function to define this, so it is generalizable for GREEN and MOT
    mold_levels = [8.5, 9.0, 9.5, 10.0, 10.5, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 14.0, 14.5, 15.0, 16.0]
    df_summary_with_grade8 = append_mold_level_loads(df_summary_with_grade8, mold_levels)

    # Step 4: Define the final total column from columns in Step 3
    df_summary_final = append_molded_tomatoes_sum(df_summary_with_grade8, mold_levels)

    return df_summary_final


# def generate_mold_grading(pdf_path):
#     raw_data = extract_ptab_mold_tables(pdf_path, pages=[16, 17, 18])
#     df_cleaned = clean_and_structure_data(raw_data)
#     df_mold = calculate_grading_values(df_cleaned, grading_percent=0.08)
#     return df_mold

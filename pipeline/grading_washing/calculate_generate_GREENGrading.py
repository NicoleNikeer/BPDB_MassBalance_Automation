# calculate_generate_GREENGrading.py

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
def append_grade4_columns(df_summary, df_green_percentage, total_tonnage, total_loads):
    """
    Appends grading percentage and frequency columns to df_summary using Grade_4%.

    Parameters:
        df_summary (pd.DataFrame): Summary table with '#Loads Accepted'.
        df_green_percentage (pd.DataFrame): Table containing 'County' and 'Grade_4%' columns.
        total_tonnage (float): Total tonnage (accepted + rejected).
        total_loads (int): Total number of loads (accepted + rejected).

    Returns:
        pd.DataFrame: df_summary with added grading columns.
    """
    # Copy Grade_4% column to avoid modifying original
    df_green_column = df_green_percentage[["County", "Grade_4%"]].copy()

    # Merge Grade_4% into df_summary on 'County'
    df_merged = pd.merge(
        df_summary,
        df_green_column,
        on="County",
        how="left"  # keep all df_summary rows
    )

    # Rename the column
    df_merged.rename(columns={"Grade_4%": "Cumulative %_Grading 4%"}, inplace=True)

    # Ensure numeric types
    df_merged["#Loads Accepted"] = df_merged["#Loads Accepted"].replace(",", "", regex=True).astype(float)
    df_merged["Cumulative %_Grading 4%"] = pd.to_numeric(df_merged["Cumulative %_Grading 4%"], errors='coerce')

    # -- Column F --
    # Calculate cumulative frequency in loads
    df_merged["Cumulative of frequency (Loads)_Grading 4%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading 4%"] / 100
    ).round(0).astype("Int64")  # Int64 allows for nulls (e.g., NaN from 'CURRENT WEEK' row)

    # -- Column G -- 
    # Tons per load
    tons_per_load_all = total_tonnage / total_loads
    # Calculate cumulative frequency in tons
    df_merged["Cumulative of frequency (tons)_Grading 4%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading 4%"] * tons_per_load_all
    ).round(0).astype("Int64")  # Keep as integer and allow NaNs

    # -- Column H: Cumulative %_Grading > 4%
    df_merged["Cumulative %_Grading > 4%"] = (
        100 - df_merged["Cumulative %_Grading 4%"]
    ).round(2)

    # -- Column I: Cumulative of frequency (Loads)_Grading > 4%
    df_merged["Cumulative of frequency (Loads)_Grading > 4%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading > 4%"] / 100
    ).round(0).astype("Int64")

    # -- Column J: Cumulative of frequency (tons)_Grading > 4%
    df_merged["Cumulative of frequency (tons)_Grading > 4%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading > 4%"] * tons_per_load_all
    ).round(0).astype("Int64")

    return df_merged


# TODO: might be better to make it generalizeable for GREEN and MOT as well. [notice] for GREEN and MOT it is not 15
# ***QUESTION***: how to define the [15]?
def append_green_level_loads(df_summary_with_grade4, green_levels):
    """
    Appends load estimates for each green level (e.g., <= 8.5%, <= 9%, etc.)
    based on 'Cumulative of frequency (tons)_Grading > 4%' column.

    Parameters:
        df_summary_with_grade4 (pd.DataFrame): Must include column 'Cumulative of frequency (tons)_Grading > 4%'.
        green_levels (list of float or str): green % levels to evaluate (e.g., [8.5, 9, 9.5]).

    Returns:
        pd.DataFrame: Input DataFrame with new columns added for each green level.
    """
    for level in green_levels:
        col_name = f"Grading <= {level}% (Loads)"

        df_summary_with_grade4[col_name] = (
            (df_summary_with_grade4["Cumulative of frequency (tons)_Grading > 4%"] / 23) * float(level) / 100
        ).round(0).astype("Int64")

    return df_summary_with_grade4


# TODO: might be better to make it generalizeable for GREEN and MOT as well. OR is it already generalizable (since we are defining green_levels generally first)?
def append_green_tomatoes_sum(df_summary_with_grade4, green_levels):
    """
    Sums green grading columns (Grading <= X% (Loads)) to compute 'Green tomatoes (tons)' column.

    Parameters:
        df_summary_with_grade4 (pd.DataFrame): DataFrame that includes green level grading columns.

    Returns:
        pd.DataFrame: Updated DataFrame with 'Green tomatoes (tons)' column added.
    """
    columns_to_sum = [f"Grading <= {x}% (Loads)" for x in green_levels]

    # Ensure all columns are numeric
    for col in columns_to_sum:
        df_summary_with_grade4[col] = pd.to_numeric(df_summary_with_grade4[col], errors='coerce')

    # Row-wise sum across selected columns
    df_summary_with_grade4["Green tomatoes (tons)"] = (
        df_summary_with_grade4[columns_to_sum].sum(axis=1)
    ).round(0).astype("Int64")

    return df_summary_with_grade4


def generate_green_grading(df_summary, pdf_path, total_tonnage, total_loads, year=None):
    """
    Generates GREEN grading results from raw PTAB data.

    Parameters:
        df_ptab_raw (pd.DataFrame): Raw PTAB data extracted from CSV or PDF.

    Returns:
        pd.DataFrame: GREEN grading results with Z and Green_%.
    """
    # Step 1: Summarize by county
    # TODO: adjust this so it's working for all years (might not be page 16)
    page_idx = _get_grading_page(year, "green", default_idx=16)  # default page 17 (index 16)
    df_green_percentage = extract_ytd_table(pdf_path, page_number=page_idx)
    print("df_green_percentage: ")
    print(df_green_percentage)

    # Step 2: Merge and calculate the 4% columns
    # TODO: adjust this so it's working for all years (might not be 4%)
    df_summary_with_grade4 = append_grade4_columns(
    df_summary=df_summary,
    df_green_percentage=df_green_percentage,
    total_tonnage=total_tonnage,
    total_loads=total_loads
)

    # Step 3: Merge with original PTAB % columns (assumes columns like "8.5%", ..., "16%" exist)
    # Green thresholds as float (column names in df_green_percentage are float, not strings)
    # TODO: might need a function to define this, so it is generalizable for GREEN and MOT
    green_levels = [4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0, 10.5, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 14.0, 14.5, 15.0, 16.0]
    df_summary_with_grade4 = append_green_level_loads(df_summary_with_grade4, green_levels)

    # Step 4: Define the final total column from columns in Step 3
    df_summary_final = append_green_tomatoes_sum(df_summary_with_grade4, green_levels)

    return df_summary_final

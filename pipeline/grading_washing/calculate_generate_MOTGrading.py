# calculate_generate_MOTGrading.py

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
def append_grade3_columns(df_summary, df_mot_percentage, total_tonnage, total_loads):
    """
    Appends grading percentage and frequency columns to df_summary using Grade_3%.

    Parameters:
        df_summary (pd.DataFrame): Summary table with '#Loads Accepted'.
        df_mot_percentage (pd.DataFrame): Table containing 'County' and 'Grade_3%' columns.
        total_tonnage (float): Total tonnage (accepted + rejected).
        total_loads (int): Total number of loads (accepted + rejected).

    Returns:
        pd.DataFrame: df_summary with added grading columns.
    """
    # Copy Grade_3% column to avoid modifying original
    df_mot_column = df_mot_percentage[["County", "Grade_3%"]].copy()

    # Merge Grade_3% into df_summary on 'County'
    df_merged = pd.merge(
        df_summary,
        df_mot_column,
        on="County",
        how="left"  # keep all df_summary rows
    )

    # Rename the column
    df_merged.rename(columns={"Grade_3%": "Cumulative %_Grading 3%"}, inplace=True)

    # Ensure numeric types
    df_merged["#Loads Accepted"] = df_merged["#Loads Accepted"].replace(",", "", regex=True).astype(float)
    df_merged["Cumulative %_Grading 3%"] = pd.to_numeric(df_merged["Cumulative %_Grading 3%"], errors='coerce')

    # -- Column F --
    # Calculate cumulative frequency in loads
    df_merged["Cumulative of frequency (Loads)_Grading 3%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading 3%"] / 100
    ).round(0).astype("Int64")  # Int64 allows for nulls (e.g., NaN from 'CURRENT WEEK' row)

    # -- Column G -- 
    # Tons per load
    tons_per_load_all = total_tonnage / total_loads
    # Calculate cumulative frequency in tons
    df_merged["Cumulative of frequency (tons)_Grading 3%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading 3%"] * tons_per_load_all
    ).round(0).astype("Int64")  # Keep as integer and allow NaNs

    # -- Column H: Cumulative %_Grading > 3%
    df_merged["Cumulative %_Grading > 3%"] = (
        100 - df_merged["Cumulative %_Grading 3%"]
    ).round(2)

    # -- Column I: Cumulative of frequency (Loads)_Grading > 3%
    df_merged["Cumulative of frequency (Loads)_Grading > 3%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading > 3%"] / 100
    ).round(0).astype("Int64")

    # -- Column J: Cumulative of frequency (tons)_Grading > 3%
    df_merged["Cumulative of frequency (tons)_Grading > 3%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading > 3%"] * tons_per_load_all
    ).round(0).astype("Int64")

    return df_merged


# TODO: might be better to make it generalizeable for GREEN and MOT as well. [notice] for GREEN and MOT it is not 15
# ***QUESTION***: how to define the [15]?
def append_mot_level_loads(df_summary_with_grade3, mot_levels):
    """
    Appends load estimates for each mot level (e.g., <= 8.5%, <= 9%, etc.)
    based on 'Cumulative of frequency (tons)_Grading > 3%' column.

    Parameters:
        df_summary_with_grade3 (pd.DataFrame): Must include column 'Cumulative of frequency (tons)_Grading > 3%'.
        mot_levels (list of float or str): Mot % levels to evaluate (e.g., [8.5, 9, 9.5]).

    Returns:
        pd.DataFrame: Input DataFrame with new columns added for each mot level.
    """
    for level in mot_levels:
        col_name = f"Grading <= {level}% (Loads)"

        df_summary_with_grade3[col_name] = (
            (df_summary_with_grade3["Cumulative of frequency (tons)_Grading > 3%"] / 25) * float(level) / 100
        ).round(0).astype("Int64")

    return df_summary_with_grade3


# TODO: might be better to make it generalizeable for GREEN and MOT as well. OR is it already generalizable (since we are defining mot_levels generally first)?
def append_mot_tomatoes_sum(df_summary_with_grade3, mot_levels):
    """
    Sums mot grading columns (Grading <= X% (Loads)) to compute 'mot tomatoes (tons)' column.

    Parameters:
        df_summary_with_grade3 (pd.DataFrame): DataFrame that includes mot level grading columns.

    Returns:
        pd.DataFrame: Updated DataFrame with 'MOT tomatoes (tons)' column added.
    """
    columns_to_sum = [f"Grading <= {x}% (Loads)" for x in mot_levels]

    # Ensure all columns are numeric
    for col in columns_to_sum:
        df_summary_with_grade3[col] = pd.to_numeric(df_summary_with_grade3[col], errors='coerce')

    # Row-wise sum across selected columns
    df_summary_with_grade3["MOT tomatoes (tons)"] = (
        df_summary_with_grade3[columns_to_sum].sum(axis=1)
    ).round(0).astype("Int64")

    return df_summary_with_grade3


def generate_mot_grading(df_summary, pdf_path, total_tonnage, total_loads, year=None):
    """
    Generates MOT grading results from raw PTAB data.

    Parameters:
        df_ptab_raw (pd.DataFrame): Raw PTAB data extracted from CSV or PDF.

    Returns:
        pd.DataFrame: MOT grading results with Z and MOT_%.
    """
    # Step 1: Summarize by county
    # TODO: adjust this so it's working for all years (might not be page 16)
    page_idx = _get_grading_page(year, "mot", default_idx=17)  # default page 18 (index 17)
    df_mot_percentage = extract_ytd_table(pdf_path, page_number=page_idx)
    print("df_mot_percentage: ")
    print(df_mot_percentage)

    # Step 2: Merge and calculate the 3% columns
    # TODO: adjust this so it's working for all years (might not be 3%)
    df_summary_with_grade3 = append_grade3_columns(
    df_summary=df_summary,
    df_mot_percentage=df_mot_percentage,
    total_tonnage=total_tonnage,
    total_loads=total_loads
)

    # Step 3: Merge with original PTAB % columns (assumes columns like "8.5%", ..., "16%" exist)
    # MOT thresholds as float (column names in df_mot_percentage are float, not strings)
    # TODO: might need a function to define this, so it is generalizable for GREEN and MOT
    mot_levels = [3.5, 4.0, 4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0, 10.5, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 14.0, 14.5, 15.0, 16.0]
    df_summary_with_grade3 = append_mot_level_loads(df_summary_with_grade3, mot_levels)

    # Step 4: Define the final total column from columns in Step 3
    df_summary_final = append_mot_tomatoes_sum(df_summary_with_grade3, mot_levels)

    return df_summary_final

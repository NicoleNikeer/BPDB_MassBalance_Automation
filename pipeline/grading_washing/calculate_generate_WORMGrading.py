# calculate_generate_WORMGrading.py

import pandas as pd


# --- v1 ---
# def append_cumulative_percent_column(df_summary):
#     """
#     Appends a 'Cumulative %' column based on the #Loads column in descending order.

#     Parameters:
#         df_summary (pd.DataFrame): Must contain a '#Loads' column.

#     Returns:
#         pd.DataFrame: Same DataFrame with 'Cumulative %' added.
#     """
#     df = df_summary.copy()

#     # Ensure numeric
#     df["#Loads"] = df["#Loads"].replace(",", "", regex=True).astype(float)

#     # Sort by #Loads descending (optional: remove if you want original order)
#     df = df.sort_values(by="#Loads", ascending=False)

#     # Compute cumulative sum as a percentage
#     total_loads = df["#Loads"].sum()
#     df["Cumulative %"] = (df["#Loads"].cumsum() / total_loads * 100).round(0).astype("Int64")

#     # Restore original order if needed:
#     df = df.sort_index()

#     return df

# --- v2 ---
def append_static_cumulative_percentage_column(df_summary):
    """
    Appends a 'Cumulative %_Grading 2%' column where all counties get 100,
    and 'CURRENT WEEK' gets 0.

    Parameters:
        df_summary (pd.DataFrame): Must contain 'County' column.

    Returns:
        pd.DataFrame: Updated with 'Cumulative %_Grading 2%' column.
    """
    df = df_summary.copy()
    df["County"] = df["County"].str.strip().str.upper()

    df["Cumulative %_Grading 2%"] = df["County"].apply(lambda x: 0 if x == "CURRENT WEEK" else 100).astype("Int64")
    return df

def assign_all_nan_column(df, column_name):
    """
    Assigns a column with all NaN values, including for 'CURRENT WEEK',
    and sets dtype to nullable integer (Int64).

    Parameters:
        df (pd.DataFrame): Input DataFrame
        column_name (str): Name of the column to create

    Returns:
        pd.DataFrame: Updated DataFrame with new NaN-filled column
    """
    df = df.copy()
    df[column_name] = pd.NA
    df[column_name] = df[column_name].astype("Int64")
    return df

# TODO: might be better to make it generalizeable for GREEN and MOT as well
def append_grade2_columns(df_summary, total_tonnage, total_loads):
    """
    Appends grading percentage and frequency columns to df_summary using Grade_2%.

    Parameters:
        df_summary (pd.DataFrame): Summary table with '#Loads Accepted'.
        df_mold_percentage (pd.DataFrame): Table containing 'County' and 'Grade_2%' columns.
        total_tonnage (float): Total tonnage (accepted + rejected).
        total_loads (int): Total number of loads (accepted + rejected).

    Returns:
        pd.DataFrame: df_summary with added grading columns.
    """

    # All cells are 100 and the last cell is 0
    df_merged = append_static_cumulative_percentage_column(df_summary)

    # Ensure numeric types
    df_merged["#Loads Accepted"] = df_merged["#Loads Accepted"].replace(",", "", regex=True).astype(float)
    df_merged["Cumulative %_Grading 2%"] = pd.to_numeric(df_merged["Cumulative %_Grading 2%"], errors='coerce')

    # -- Column F --
    # Calculate cumulative frequency in loads
    df_merged["Cumulative of frequency (Loads)_Grading 2%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading 2%"] / 100
    ).round(0).astype("Int64")  # Int64 allows for nulls (e.g., NaN from 'CURRENT WEEK' row)

    # -- Column G -- 
    # Tons per load
    tons_per_load_all = total_tonnage / total_loads
    # Calculate cumulative frequency in tons
    df_merged["Cumulative of frequency (tons)_Grading 2%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading 2%"] * tons_per_load_all
    ).round(0).astype("Int64")  # Keep as integer and allow NaNs

    # -- Column H: Cumulative %_Grading >2%
    df_merged["Cumulative %_Grading > 2%"] = (
        100 - df_merged["Cumulative %_Grading 2%"]
    ).round(2)

    # -- Column I: Cumulative of frequency (Loads)_Grading >2%
    df_merged["Cumulative of frequency (Loads)_Grading > 2%"] = (
        df_merged["#Loads Accepted"] * df_merged["Cumulative %_Grading > 2%"] / 100
    ).round(0).astype("Int64")

    # -- Column J: Cumulative of frequency (tons)_Grading >2%
    df_merged["Cumulative of frequency (tons)_Grading > 2%"] = (
        df_merged["Cumulative of frequency (Loads)_Grading > 2%"] * tons_per_load_all
    ).round(0).astype("Int64")

    return df_merged


def generate_worm_grading(df_summary, pdf_path, total_tonnage, total_loads):
    """
    Generates WORM grading results from raw PTAB data.

    Parameters:
        df_ptab_raw (pd.DataFrame): Raw PTAB data extracted from CSV or PDF.

    Returns:
        pd.DataFrame: MOLD grading results with Z and Molded_%.
    """
    # Step 1: Merge and calculate the 2% columns
    # TODO: adjust this so it's working for all years (might not be 2%)
    df_summary_with_grade2 = append_grade2_columns(
    df_summary=df_summary,
    total_tonnage=total_tonnage,
    total_loads=total_loads
)

    return df_summary_with_grade2


# def generate_mold_grading(pdf_path):
#     raw_data = extract_ptab_mold_tables(pdf_path, pages=[16, 17, 18])
#     df_cleaned = clean_and_structure_data(raw_data)
#     df_mold = calculate_grading_values(df_cleaned, grading_percent=0.08)
#     return df_mold

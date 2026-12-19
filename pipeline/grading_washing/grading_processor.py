# grading_processor.py

import pandas as pd
import re
import pdfplumber


def summarize_ptab_loads(df_ptab):
    """
    Summarize PTAB loads into a county-level report with total, rejected, and accepted loads.

    Parameters:
        df_ptab (pd.DataFrame): Input DataFrame with columns:
            - 'County'
            - 'Delivered_Loads_YTD' (accepted loads)
            - 'Processor_Rejected_Loads_YTD' (rejected loads)

    Returns:
        pd.DataFrame: Formatted summary table with totals.
    """
    df_ptab = df_ptab.copy()  # <--- add this line to avoid modifying the original df
    df_ptab = df_ptab[~df_ptab["County"].str.strip().str.upper().str.contains("CURRENT WEEK")]
    
    # Ensure numeric format
    df_ptab["Delivered_Loads_YTD"] = df_ptab["Delivered_Loads_YTD"].replace(',', '', regex=True).astype(int)
    df_ptab["Processor_Rejected_Loads_YTD"] = df_ptab["Processor_Rejected_Loads_YTD"].replace(',', '', regex=True).astype(int)

    # Compute total loads
    df_ptab["#Loads"] = df_ptab["Delivered_Loads_YTD"] + df_ptab["Processor_Rejected_Loads_YTD"]

    # Build output DataFrame
    df_summary = df_ptab[["County", "#Loads", "Processor_Rejected_Loads_YTD", "Delivered_Loads_YTD"]].copy()
    df_summary.columns = ["County", "#Loads", "#Loads Rejected", "#Loads Accepted"]

    # Add totals row
    total_row = pd.DataFrame({
        "County": ["CURRENT WEEK"],
        "#Loads": [df_summary["#Loads"].sum()],
        "#Loads Rejected": [df_summary["#Loads Rejected"].sum()],
        "#Loads Accepted": [df_summary["#Loads Accepted"].sum()]
    })

    df_summary = pd.concat([df_summary, total_row], ignore_index=True)

    # Format numbers with commas for readability
    df_summary[["#Loads", "#Loads Rejected", "#Loads Accepted"]] = df_summary[
        ["#Loads", "#Loads Rejected", "#Loads Accepted"]
    ].map(lambda x: f"{int(x):,}" if pd.notnull(x) else x)

    return df_summary

def convert_df_summary_to_int(df, numeric_columns=None):
    """
    Converts string-formatted numeric columns in the summary DataFrame to integers.
    
    Parameters:
        df (pd.DataFrame): Input DataFrame with comma-formatted numbers (e.g., '91,257')
        numeric_columns (list or None): List of columns to convert. If None, default PTAB columns are used.
    
    Returns:
        pd.DataFrame: Updated DataFrame with numeric columns as integers
    """
    if numeric_columns is None:
        numeric_columns = ["#Loads", "#Loads Rejected", "#Loads Accepted"]
    
    for col in numeric_columns:
        df[col] = df[col].replace(',', '', regex=True).astype(int)

    return df


def create_df_summary(df):
    """Summarize by county"""
    df_summary = summarize_ptab_loads(df) # start building the MOLD table
    df_summary = convert_df_summary_to_int(df_summary) # convert str to int
    return df_summary

def extract_totals_from_current_week(df_summary, df_ptab):
    """
    Extracts total loads and tonnage from the 'CURRENT WEEK' row in both df_summary and df_ptab.

    Parameters:
        df_summary (pd.DataFrame): Summary DataFrame with '#Loads', '#Loads Accepted', '#Loads Rejected'.
        df_ptab (pd.DataFrame): Raw PTAB DataFrame with 'Delivered_Tonnage_YTD', 'Processor_Rejected_Tonnage_YTD'.

    Returns:
        tuple: (TOTAL_LOADS, TOTAL_LOADS_ACCEPTED, TOTAL_LOADS_REJECTED,
                TOTAL_TONNAGE, TOTAL_TONNAGE_ACCEPTED, TOTAL_TONNAGE_REJECTED)

    Raises:
        ValueError: If 'CURRENT WEEK' row is not found in either input DataFrame.
    """
    # Normalize for comparison
    df_summary["County"] = df_summary["County"].str.strip().str.upper()
    df_ptab["County"] = df_ptab["County"].str.strip().str.upper()

    if "CURRENT WEEK" not in df_summary["County"].values:
        raise ValueError("'CURRENT WEEK' not found in df_summary")

    if "CURRENT WEEK" not in df_ptab["County"].values:
        raise ValueError("'CURRENT WEEK' not found in df_ptab")

    row_summary = df_summary[df_summary["County"] == "CURRENT WEEK"].copy()
    row_ptab = df_ptab[df_ptab["County"] == "CURRENT WEEK"].copy()

    total_loads_accepted = int(row_summary["#Loads Accepted"].replace(",", "", regex=True).values[0])
    total_loads_rejected = int(row_summary["#Loads Rejected"].replace(",", "", regex=True).values[0])
    total_loads = int(row_summary["#Loads"].replace(",", "", regex=True).values[0])

    total_tonnage_accepted = int(row_ptab["Delivered_Tonnage_YTD"].replace(",", "", regex=True).values[0])
    total_tonnage_rejected = int(row_ptab["Processor_Rejected_Tonnage_YTD"].replace(",", "", regex=True).values[0])
    total_tonnage = total_tonnage_accepted + total_tonnage_rejected

    return (
        total_loads, total_loads_accepted, total_loads_rejected,
        total_tonnage, total_tonnage_accepted, total_tonnage_rejected
    )

def find_second_load_occurrence(lst, value):
    count = 0
    for idx, item in enumerate(lst):
        if item == value:
            count += 1
            if count == 2:
                return idx
    return -1  # Not found

def extract_clean_columns(raw_columns, second_idx):
    # Extract percentage columns after second '#Loads'
    grade_columns = [f"Grade_{val}" for val in raw_columns[second_idx + 1:]]

    # Final list: keep County and first #Loads, then add cleaned grading columns
    return ['County', '#Loads'] + grade_columns

# TODO: Adjust this so it is also working for GREEN, MOT
def extract_ytd_table(pdf_path, page_number):
    """
    Extracts 'Year To Date' MOLD grading data from page 16 of FINAL22.pdf. (GREEN page 17, MOT page 18)
    Keeps both county and summary rows (e.g., CURRENT WEEK:), and uses only integer YTD values.
    """
    with pdfplumber.open(pdf_path) as pdf:
        lines = pdf.pages[page_number].extract_text().split('\n')

    data = []
    for line in lines:
        line = re.sub(r"\s+", " ", line).strip()
        tokens = line.split(" ")

        if tokens[0] == 'County':   # MOLD, GREEN, MOT have varied number of cells in the table
            tokens_len = len(tokens)
            second_index = find_second_load_occurrence(tokens, '#Loads')
            county_columns = tokens.copy()

    for line in lines:
        line = re.sub(r"\s+", " ", line).strip()
        tokens = line.split(" ")

        if len(tokens) < tokens_len:
            continue  # must have at least full county + week + YTD info

        try:
            # Extract last [second_index] tokens as YTD values
            last_second_index_tokens = tokens[-second_index+1:]

            # Parse as integers (should be all int — not float)
            ytd_values = [int(token.replace(",", "")) for token in last_second_index_tokens]

            if tokens[0] == "CURRENT":
                county = tokens[0] + " " + tokens[1][:-1]
            elif len(tokens) == tokens_len + 1:  # Two-word county name
                county = tokens[0] + " " + tokens[1]
            elif len(tokens) == tokens_len:  # Single-word county name
                county = tokens[0]
            else:
                print(f"Skipping line due to unexpected format: {line}")
                continue
            
            data.append([county] + ytd_values)

        except Exception as e:
            print(f"⚠️ Skipping line: {line}\n  ↪ {e}")
            continue

    columns = extract_clean_columns(county_columns, second_idx=second_index)

    df = pd.DataFrame(data, columns=columns)

    return df.reset_index(drop=True)


# def calculate_percent_column(df, col_name, total_col="#Loads"):
#     """Helper to calculate percentage column from counts."""
#     df[col_name + "_%"] = df[col_name] / df[total_col]
#     return df


# def sum_grading_columns(df, start_col="8.5%", end_col="16%"):
#     """
#     Sum grading columns from start_col to end_col (inclusive).
#     Assumes they exist in the DataFrame in order.
#     """
#     cols = list(df.columns)
#     start_idx = cols.index(start_col)
#     end_idx = cols.index(end_col)
#     df["Z"] = df.iloc[:, start_idx:end_idx + 1].sum(axis=1)
#     return df


# def apply_grading_threshold(df, percent_threshold=0.08):
#     """
#     Apply threshold on column Z to compute Molded_% or other grading metrics.
#     """
#     df["Molded_%"] = df["Z"] / df["#Loads"]
#     df["Exceeds_Threshold"] = df["Molded_%"] > percent_threshold
#     return df


# Save final DataFrame to a CSV file
def save_to_csv(df, filename):
    df.to_csv(filename, index=False)
    print(f"Saved: {filename}")


# def extract_ptab_mold_tables(pdf_path, pages):
#     # extract raw mold table data from PDF
#     pass

# def clean_and_structure_data(raw_data):
#     # parse and organize into a structured DataFrame
#     pass

# def calculate_grading_values(df, grading_percent):
#     # sum columns K to Y to get Z, apply 8% (or other) to compute values
#     pass

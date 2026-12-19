# --- mass_balance_processor.py ---

import pandas as pd
import numpy as np
from decimal import Decimal, ROUND_HALF_UP
import os


def locate_after_counties(df_ptab, subcounties):
    """
    Return the county name that appears after each subcounty in df_ptab,
    preserving original casing and matching case-insensitively.

    Parameters:
    - df_ptab: original DataFrame with a 'County' column
    - subcounties: list of county names (e.g. ["Santa Clara", "Tulare"])

    Returns:
    - List of after-counties with original casing
    """
    after_counties = []
    county_col = df_ptab['County'].astype(str)

    # Create a lowercase version for matching
    county_col_lower = county_col.str.strip().str.lower()
    subcounties_clean = [name.strip().lower() for name in subcounties]

    for sub in subcounties_clean:
        match_idx = county_col_lower[county_col_lower == sub].index
        if not match_idx.empty and match_idx[0] + 1 < len(df_ptab):
            after_county = df_ptab.iloc[match_idx[0] + 1]['County']
            after_counties.append(after_county)
        else:
            after_counties.append(None)

    return after_counties

def format_county_names_titlecase(county_list):
    """
    Convert each county name in a list to title case.
    E.g., 'SANTA CLARA' -> 'Santa Clara'

    Parameters:
    - county_list: list of county names (str)

    Returns:
    - List with county names in title case
    """
    return [name.strip().title() for name in county_list]


# Round a float to fixed decimal places using ROUND_HALF_UP
def custom_round_forlist(value, digits=2):
    return float(Decimal(str(value)).quantize(Decimal('1.' + '0'*digits), rounding=ROUND_HALF_UP))

# Round a float to integer using ROUND_HALF_UP
def custom_round_int_fordf(value):
    if pd.isna(value):
        return value
    return int(Decimal(str(value)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))

# Load and preprocess a CSV file: remove commas, convert numeric columns
# def preprocess_csv(path):
#     df = pd.read_csv(path)
#     df = df.replace({',': '', '(D)': None}, regex=True)
#     for col in df.columns:
#         if col != 'County':
#             df[col] = pd.to_numeric(df[col], errors='coerce')
#     return df

# v2.
def preprocess_csv(path):
    df = pd.read_csv(path)

    # Identify all columns except 'County'
    numeric_cols = [col for col in df.columns if col != 'County']
    
    # Replace commas and '(D)' only in numeric columns
    df[numeric_cols] = df[numeric_cols].replace({',': '', r'\(D\)': None}, regex=True)
    
    # Convert those columns to numeric
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors='coerce')

    return df

# Add a synthetic "Other Counties" row as the sum of specified subcounties
def add_other_counties_row(df, subcounties):
    """
    Add a new row 'Other Counties' by summing the rows of the specified subcounties.
    """
    df_copy = df.copy()
    df_copy['County'] = df_copy['County'].str.strip().str.upper()
    subcounties = [c.upper() for c in subcounties]
    numeric_cols = df_copy.columns[1:]  # assume first column is 'County'
    summed_series = df_copy[df_copy['County'].isin(subcounties)][numeric_cols].sum()
    summed_row = summed_series.tolist()
    df_copy.loc[len(df_copy)] = ['Other Counties'] + summed_row
    # Optional: move the row one position up (like original logic)
    if len(df_copy) >= 2:
        df_copy.iloc[-1], df_copy.iloc[-2] = df_copy.iloc[-2].copy(), df_copy.iloc[-1].copy()
    return df_copy

# Insert blank rows for specified counties after designated anchor counties
def insert_blank_rows(df, county_list, after_counties):
    """
    Insert blank rows for each county in county_list directly before each corresponding after_county.
    Handles arbitrary number of counties.
    """
    df_copy = df.copy()
    template_row = {col: 0 for col in df.columns if col != 'County'}
    # Build a new DataFrame inserting each new row before its reference
    for insert_county, after_county in zip(county_list, after_counties):
        idx = df_copy[df_copy['County'] == after_county].index[0]
        df1 = df_copy.iloc[:idx].copy()
        df2 = df_copy.iloc[idx:].copy()
        df1.loc[len(df1)] = [insert_county] + list(template_row.values())
        df_copy = pd.concat([df1, df2], ignore_index=True)
    return df_copy

# Compute core mass balance columns from NASS and PTAB input DataFrames
def compute_mass_balance(df_nass, df_ptab):

    # Counties should exist in both NASS and PTAB
    # Standardize county names: strip whitespace, title case
    df_nass['County'] = df_nass['County'].str.strip().str.title()
    df_ptab['County'] = df_ptab['County'].str.strip().str.title()

    # Define invalid non-county entries to exclude from comparison
    invalid_entries = {'Current Week', 'Prior Week', 'Prior Year', 'To Date', '', None}

    # Get valid counties from both
    nass_counties = set(df_nass['County'].dropna().unique()) - invalid_entries
    ptab_counties = set(df_ptab['County'].dropna().unique()) - invalid_entries

    # Determine intersection, then explicitly add 'Other Counties' and 'Total'
    common_counties = (nass_counties & ptab_counties) | {'Other Counties', 'Total'}
    print('common_counties: ', common_counties)

    # Filter both DataFrames to only these counties
    nass_filtered = df_nass[df_nass['County'].isin(common_counties)].reset_index(drop=True)
    ptab_filtered = df_ptab[df_ptab['County'].isin(common_counties)].reset_index(drop=True)

    # # Optional: sort by county name to align rows
    # nass_filtered = nass_filtered.sort_values('County').reset_index(drop=True)
    # ptab_filtered = ptab_filtered.sort_values('County').reset_index(drop=True)

    print(nass_filtered)
    print(ptab_filtered)

    df = pd.DataFrame()
    df['County'] = nass_filtered['County']
    df['A - Planted (NASS)_Overall'] = nass_filtered['Area_Planted']
    df['D - Yield (NASS)_Overall'] = nass_filtered['Yield_per_Acre']
    df['F - Rejected_Overall'] = ptab_filtered['Processor_Rejected_Tonnage_YTD']
    df['G - Accepted_Overall'] = ptab_filtered['Delivered_Tonnage_YTD']

    df.insert(df.columns.get_loc('F - Rejected_Overall'), 'A - Production (PTAB)_Overall', df['F - Rejected_Overall'] + df['G - Accepted_Overall'])
    df.insert(df.columns.get_loc('F - Rejected_Overall'), 'B - Harvested (Calculated)_Overall', df['A - Production (PTAB)_Overall'] / df['D - Yield (NASS)_Overall'])
    df.insert(df.columns.get_loc('F - Rejected_Overall'), 'C - Unharvested (Calculated)_Overall', df['A - Planted (NASS)_Overall'] - df['B - Harvested (Calculated)_Overall'])
    df.insert(df.columns.get_loc('F - Rejected_Overall'), 'Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall', df['C - Unharvested (Calculated)_Overall'] * df['D - Yield (NASS)_Overall'])

    return df.round(2)

# Assign values from "Other Counties" to the listed subcounties (e.g., for Yield, etc.)
# # v1
# def correct_other_county_subtotals(df, subcounties):
#     value_to_assign = df.loc[df['County'] == 'Other Counties', 'D - Yield (NASS)_Overall'].values[0]
#     for county in subcounties:
#         df.loc[df['County'] == county, 'D - Yield (NASS)_Overall'] = value_to_assign
#         prod = df.loc[df['County'] == county, 'A - Production (PTAB)_Overall'].values[0]
#         print("prod", prod)
#         print("value_to_assign", value_to_assign)
#         df.loc[df['County'] == county, 'A - Planted (NASS)_Overall'] = round(prod / value_to_assign)
#         df.loc[df['County'] == county, 'B - Harvested (Calculated)_Overall'] = round(prod / value_to_assign)
#         df.loc[df['County'] == county, 'C - Unharvested (Calculated)_Overall'] = (
#             df.loc[df['County'] == county, 'A - Planted (NASS)_Overall'] -
#             df.loc[df['County'] == county, 'B - Harvested (Calculated)_Overall']
#         )
#         df.loc[df['County'] == county, 'Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall'] = (
#             df.loc[df['County'] == county, 'C - Unharvested (Calculated)_Overall'] * value_to_assign
#         )
#     return df
#
# v2 (if value_to_assign is NaN, then "Other Counties" is not contributing any valid value and the listed subcounties should be treated independently)
def correct_other_county_subtotals(df, subcounties):
    # Get the value from 'Other Counties'
    value_to_assign = df.loc[df['County'] == 'Other Counties', 'D - Yield (NASS)_Overall'].values[0]

    # If it's NaN or missing, treat subcounties as normal and do nothing
    if pd.isna(value_to_assign):
        print("⚠️ 'Other Counties' has no yield value. Subcounties will not be adjusted.")
        return df

    # Otherwise, assign the values to each subcounty
    for county in subcounties:
        if county not in df['County'].values:
            print(f"⚠️ Skipping {county}: not found in dataframe.")
            continue

        df.loc[df['County'] == county, 'D - Yield (NASS)_Overall'] = value_to_assign

        prod = df.loc[df['County'] == county, 'A - Production (PTAB)_Overall'].values[0]
        planted = round(prod / value_to_assign, 2)

        df.loc[df['County'] == county, 'A - Planted (NASS)_Overall'] = planted
        df.loc[df['County'] == county, 'B - Harvested (Calculated)_Overall'] = planted

        df.loc[df['County'] == county, 'C - Unharvested (Calculated)_Overall'] = 0
        df.loc[df['County'] == county, 'Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall'] = 0

    return df

# Distribute "Other Counties" planted area to subcounties by production ratio
# # v1
# def normalize_planted_based_on_ratio(df, subcounties):
#     values = [df.loc[df['County'] == c, 'A - Production (PTAB)_Overall'].values[0] for c in subcounties]
#     total = sum(values)
#     ratios = [v / total if total != 0 else float('nan') for v in values]
#     rounded_ratios = [custom_round_forlist(r) for r in ratios]

#     other_value = df.loc[df['County'] == 'Other Counties', 'A - Planted (NASS)_Overall'].values[0]
#     for c, r in zip(subcounties, rounded_ratios):
#         df.loc[df['County'] == c, 'A - Planted (NASS)_Overall'] = custom_round_int_fordf(other_value * r)
#     return df
#
# v2 (Use this step only when subcounties need to "inherit" values from "Other Counties". Skip it when subcounties already have real, usable planted area. Add Logging to normalize_planted_based_on_ratio.)
def normalize_planted_based_on_ratio(df, subcounties):
    updated_counties = []  # log of changed subcounties

    # The preceding step fills suppressed counties with production/yield.
    # Those estimates are not observed planted acreage and must not suppress
    # allocation of the reported NASS group total.
    group = df.loc[df['County'] == 'Other Counties', 'A - Planted (NASS)_Overall']
    if not subcounties or group.empty or pd.isna(group.iloc[0]) or group.iloc[0] <= 0:
        return df, updated_counties
    df['A - Planted (NASS)_Overall'] = df['A - Planted (NASS)_Overall'].astype(float)

    # Get production values for each subcounty
    values = []
    for c in subcounties:
        try:
            val = df.loc[df['County'] == c, 'A - Production (PTAB)_Overall'].values[0]
            values.append(val if not pd.isna(val) else 0)
        except IndexError:
            values.append(0)

    total = sum(values)
    if total == 0:
        print("⚠️ Total production of subcounties is 0. Skipping planted distribution.")
        return df, updated_counties

    ratios = [v / total for v in values]
    # Round acreage only, not the allocation shares.

    try:
        other_value = df.loc[df['County'] == 'Other Counties', 'A - Planted (NASS)_Overall'].values[0]
    except IndexError:
        print("⚠️ 'Other Counties' planted value missing.")
        return df, updated_counties

    if pd.isna(other_value):
        print("⚠️ 'Other Counties' planted value is NaN. Skipping.")
        return df, updated_counties

    # Update each subcounty
    allocations = [round(other_value * r, 2) for r in ratios]
    allocations[-1] = round(other_value - sum(allocations[:-1]), 2)
    for c, new_val in zip(subcounties, allocations):
        df.loc[df['County'] == c, 'A - Planted (NASS)_Overall'] = new_val
        updated_counties.append((c, new_val))

    return df, updated_counties


# Incrementally adjust yield upward until Harvested <= Planted for each subcounty
# # v1
# def adjust_yield_until_harvested_is_valid(df, subcounties):
#     for county in subcounties:
#         idx = df[df['County'] == county].index[0]
#         planted = df.at[idx, 'A - Planted (NASS)_Overall']
#         production = df.at[idx, 'A - Production (PTAB)_Overall']
#         yield_value = df.at[idx, 'D - Yield (NASS)_Overall']
#         harvested = production / yield_value
#         while harvested > planted and yield_value > 0.1:
#             yield_value += 0.1
#             harvested = production / yield_value
#         df.at[idx, 'D - Yield (NASS)_Overall'] = round(yield_value, 2)
#         df.at[idx, 'B - Harvested (Calculated)_Overall'] = round(harvested, 2)
#     return df
#
# v2 (If "Other Counties" or "Total" has 0 or NaN for planted or production, they’ll break the yield-adjustment loop. Prevent this by explicitly skipping those rows)
def adjust_yield_until_harvested_is_valid(df, subcounties, max_yield=1000):
    for county in subcounties:
        if county in ['Other Counties', 'Total']:
            continue  # skip special rows

        idx = df[df['County'] == county].index[0]
        planted = df.at[idx, 'A - Planted (NASS)_Overall']
        production = df.at[idx, 'A - Production (PTAB)_Overall']
        yield_value = df.at[idx, 'D - Yield (NASS)_Overall']

        # Skip if any essential value is zero or NaN
        if planted == 0 or production == 0 or pd.isna(planted) or pd.isna(production) or pd.isna(yield_value):
            continue

        harvested = production / yield_value
        iteration = 0
        while harvested > planted and yield_value < max_yield:
            yield_value += 0.1
            harvested = production / yield_value
            iteration += 1
            if iteration > 1000:
                print(f"⚠️ Loop limit hit in county: {county}")
                break

        df.at[idx, 'D - Yield (NASS)_Overall'] = round(yield_value, 2)
        df.at[idx, 'B - Harvested (Calculated)_Overall'] = round(harvested, 2)

    return df


# Recalculate all mass balance columns (harvested, unharvested, by-product) after updates
def recalculate_all_columns(df):
    df['B - Harvested (Calculated)_Overall'] = df['A - Production (PTAB)_Overall'] / df['D - Yield (NASS)_Overall']
    df['C - Unharvested (Calculated)_Overall'] = df['A - Planted (NASS)_Overall'] - df['B - Harvested (Calculated)_Overall']
    df['Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall'] = df['C - Unharvested (Calculated)_Overall'] * df['D - Yield (NASS)_Overall']
    return df.round(2)

# Identify and fix counties where Harvested > Planted (i.e., negative Unharvested)
# # v1
# def fix_negative_counties(df, df_nass):
#     """
#     Identify counties where Harvested > Planted and fix them.
#     - If a difference between Area_Planted and Area_Harvested exists in df_nass, adjust Planted.
#     - Otherwise, increase Yield iteratively until Harvested <= Planted.
#     """
#     for idx, row in df.iterrows():
#         county = row['County']
#         if county in ['Other Counties', 'Total']:
#             continue

#         planted = row['A - Planted (NASS)_Overall']
#         harvested = row['B - Harvested (Calculated)_Overall']

#         if harvested > planted:
#             if county in df_nass['County'].values:
#                 nass_row = df_nass[df_nass['County'] == county].iloc[0]
#                 if 'Area_Harvested' in nass_row:
#                     planted_val = nass_row['Area_Planted']
#                     harvested_val = nass_row['Area_Harvested']
#                     diff = abs(planted_val - harvested_val)
#                     if diff != 0:
#                         df.at[idx, 'A - Planted (NASS)_Overall'] = df.at[idx, 'B - Harvested (Calculated)_Overall'] + diff
#                         continue

#             # If no diff available or doesn't resolve, increase yield
#             prod = df.at[idx, 'A - Production (PTAB)_Overall']
#             yield_val = df.at[idx, 'D - Yield (NASS)_Overall']
#             harvested = prod / yield_val
#             while harvested > planted and yield_val > 0.1:
#                 yield_val += 0.1
#                 harvested = prod / yield_val
#             df.at[idx, 'D - Yield (NASS)_Overall'] = round(yield_val, 2)
#             df.at[idx, 'B - Harvested (Calculated)_Overall'] = round(harvested, 2)

#     return recalculate_all_columns(df)
#
# v2 (If "Other Counties" or "Total" has 0 or NaN for planted or production, they’ll break the yield-adjustment loop. Prevent this by explicitly skipping those rows)
def fix_negative_counties(df, df_nass, max_yield=1000):
    """
    Identify counties where Harvested > Planted and fix them.
    - If a difference between Area_Planted and Area_Harvested exists in df_nass, adjust Planted.
    - Otherwise, increase Yield iteratively until Harvested <= Planted.
    """
    # Acreage adjustments can be fractional; preserve them under pandas 3.
    df['A - Planted (NASS)_Overall'] = df['A - Planted (NASS)_Overall'].astype(float)
    for idx, row in df.iterrows():
        county = row['County']
        if county in ['Other Counties', 'Total']:
            continue  # skip special rows

        planted = row['A - Planted (NASS)_Overall']
        harvested = row['B - Harvested (Calculated)_Overall']

        # Skip if essential values are invalid
        if pd.isna(planted) or pd.isna(harvested) or planted == 0:
            continue

        if harvested > planted:
            # Option 1: Adjust using NASS Area_Harvested difference
            if county in df_nass['County'].values:
                nass_row = df_nass[df_nass['County'] == county].iloc[0]
                if 'Area_Planted' in nass_row and 'Area_Harvested' in nass_row:
                    planted_val = nass_row['Area_Planted']
                    harvested_val = nass_row['Area_Harvested']
                    diff = abs(planted_val - harvested_val)
                    if not pd.isna(diff) and diff != 0:
                        df.at[idx, 'A - Planted (NASS)_Overall'] = harvested + diff
                        continue

            # Option 2: Incrementally increase yield until harvested <= planted
            prod = df.at[idx, 'A - Production (PTAB)_Overall']
            yield_val = df.at[idx, 'D - Yield (NASS)_Overall']

            if pd.isna(prod) or pd.isna(yield_val) or yield_val == 0:
                continue

            new_harvested = prod / yield_val
            iteration = 0
            while new_harvested > planted and yield_val < max_yield:
                yield_val += 0.1
                new_harvested = prod / yield_val
                iteration += 1
                if iteration > 1000:
                    print(f"⚠️ Yield adjustment exceeded safe loop count for {county}")
                    break

            df.at[idx, 'D - Yield (NASS)_Overall'] = round(yield_val, 2)
            df.at[idx, 'B - Harvested (Calculated)_Overall'] = round(new_harvested, 2)

    return recalculate_all_columns(df)


# Clear internal details in "Other Counties" row to avoid misinterpretation
def clear_other_county_detail(df):
    df.loc[df['County'] == 'Other Counties', [
        'A - Production (PTAB)_Overall',
        'B - Harvested (Calculated)_Overall',
        'C - Unharvested (Calculated)_Overall',
        'Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall',
        'F - Rejected_Overall', 'G - Accepted_Overall'
    ]] = np.nan
    return df

# Recalculate summary row "Total" by summing relevant columns from other rows
def recalculate_total(df):
    total_index = df.index[df['County'] == 'Total']
    if total_index.empty:
        return df
    total_index = total_index[0]
    sum_cols = [
        'A - Planted (NASS)_Overall',
        'B - Harvested (Calculated)_Overall',
        'C - Unharvested (Calculated)_Overall',
        'Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall',
        'F - Rejected_Overall', 'G - Accepted_Overall'
    ]
    mask = (df['County'] != 'Total') & (df['County'] != 'Other Counties')
    for col in sum_cols:
        df.at[total_index, col] = round(df.loc[mask, col].sum(skipna=True), 2)

    county = "Total"
    row_index = df[df["County"] == county].index[0]
    df.at[row_index, "A - Production (PTAB)_Overall"] = df.at[row_index, "F - Rejected_Overall"] + df.at[row_index, "G - Accepted_Overall"]

    return df

# Save final DataFrame to a CSV file
def save_to_csv(df, filename):
    df.to_csv(filename, index=False)
    print(f"Saved: {filename}")

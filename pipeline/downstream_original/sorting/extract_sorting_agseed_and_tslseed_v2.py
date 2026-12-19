import os
import pandas as pd
import numpy as np
from sorting_processor_v2 import pdf_to_images, extract_text_blocks, group_into_rows, rows_to_dataframe
from extract_tables_with_paddleocr import process_file
from extract_tsl_variety_guide_v2 import extract_all_tables

# ---- Add near the top (after imports) ----
DEBUG_DIR = "outputs"
os.makedirs(DEBUG_DIR, exist_ok=True)

def _ensure_ppb_source(df):
    if "PPB_source" not in df.columns:
        df["PPB_source"] = np.where(df.get("PPB").notna(), "original", None)
    return df

# ========== PART 1: OCR IMAGE PROCESSING AND TABLE EXTRACTION ==========

def extract_tables_from_images(image_paths: list, output_dir: str = "output_tables") -> None:
    """
    Converts images to CSVs using OCR and table formatting logic.
    Each table extracted from an image is saved as a CSV file.
    """
    os.makedirs(output_dir, exist_ok=True)
    for image_path in image_paths:
        print(f"🖼️ Processing image: {image_path}")
        blocks = extract_text_blocks(image_path)
        grouped_rows = group_into_rows(blocks)
        df = rows_to_dataframe(grouped_rows)

        base = os.path.splitext(os.path.basename(image_path))[0]
        output_path = f"{output_dir}/{base}_table.csv"
        df.to_csv(output_path, index=False)
        print(f"✅ Saved: {output_path}")

# ========== PART 2: CLEANING & UNIFYING OCR OUTPUT ==========

# Optional PPB backfill logic to fix misaligned rows (due to OCR errors)
# It does: row-wise check or correction for misaligned PPB values due to OCR shifting data right
# -- version 1
def backfill_ppb_column(df: pd.DataFrame) -> pd.DataFrame:
    if "PPB" not in df.columns:
        print("⚠️ Skipping PPB backfill: 'PPB' column not found in dataframe.")
        return df  # Skip backfilling
    
    valid_ppb_values = {"THIN", "THICK", "INTER"}
    print("Current columns:", df.columns.tolist())
    ppb_index = df.columns.get_loc("PPB")

    for i, row in df.iterrows():
        ppb_value = row["PPB"]
        if pd.isna(ppb_value) or (isinstance(ppb_value, str) and ppb_value.upper().strip() not in valid_ppb_values):
            num_nans = row.isna().sum()
            target_index = ppb_index - num_nans
            if 0 <= target_index < len(df.columns):
                new_value = row.iloc[target_index]
                if pd.notna(new_value):
                    df.at[i, "PPB"] = new_value
    return df

def clean_variety_csvs(csv_paths: list, final_columns: list) -> pd.DataFrame:
    """
    Cleans OCR-generated CSVs and combines them into a single standardized DataFrame.
    It finds the first row containing 'VARIETY' and uses the row after as the header.
    """
    cleaned_dfs = []
    for path in csv_paths:
        df = pd.read_csv(path, header=None)
        
        # Assign temporary column names
        df.columns = [f"col_{i}" for i in range(df.shape[1])]

        # Detect the header row containing "VARIETY"
        header_row_index = df.apply(lambda row: row.astype(str).str.contains("VARIETY", case=False).any(), axis=1)
        header_indices = df[header_row_index].index.tolist()
        
        if header_indices:
            header_idx = header_indices[0]
            df_data = df.iloc[header_idx + 1:].reset_index(drop=True)
            
            # Assign correct column names (only up to number of columns found)
            df_data.columns = final_columns[:df_data.shape[1]]
            
            cleaned_dfs.append(df_data)

    # Combine all the valid tables
    final_df = pd.concat(cleaned_dfs, ignore_index=True)

    final_df = backfill_ppb_column(final_df)

    return final_df 

# ========== PART 3: PPB LOGIC (from BRIX or default list) ==========

# def assign_ppb(val):
#     """
#     Converts descriptor or numeric PPB values to standardized float.
#     For descriptor: Low -> 4.86, Medium -> 3.97, High -> 3.10
#     """
#     ppb_map = {"THIN": 4.86, "INTER": 3.97, "THICK": 3.10}
#     if isinstance(val, str) and val.strip() in ppb_map:
#         return ppb_map[val.strip()]
#     try:
#         fval = float(val)
#         return fval if not pd.isna(fval) else None
#     except:
#         return None

# def analyze_and_assign_missing_ppb(df: pd.DataFrame) -> pd.DataFrame:
#     """
#     For varieties missing PPB and matching known defaults, assign 3.10.
#     """
#     # List of unclassified varieties to assign default PPB = 3.10 (if still missing)
#     default_varieties = [
#         'BQ312', 'H2015', 'H5706', 'H577TRIAL', 'MISCTRIAL555', 'MIX565', 'UNCODED',
#         'SV0599', 'H1994', 'BP48', 'LS0204', 'H1311', 'H1657', 'N6459', 'N6460',
#         'SSA6377', 'UNCODEDOTHER991', 'BP93', 'HYPEEL108', 'H1161', 'N6407', 'N6485',
#         'BP60', 'SSA262', 'BP34', 'SSA198', 'H1901', 'UG3817', 'UG10217', 'SVTM9022'
#     ]
#     df["PPB"] = df["PPB"].apply(assign_ppb)
#     df.loc[
#         (df["Variety"].isin(default_varieties)) & (df["PPB"].isna()),
#         "PPB"
#     ] = 3.10
#     return df

def assign_ppb_value_only(val):
    ppb_map = {"THIN": 4.86, "INTER": 3.97, "THICK": 3.10, "Medium": 3.97}
    if isinstance(val, str):
        key = val.strip()
        if key in ppb_map:
            return ppb_map[key]
        # fall through to numeric parse if it's a numeric string
    try:
        fval = float(val)
        return fval if not pd.isna(fval) else None
    except Exception:
        return None

def analyze_and_assign_missing_ppb(df: pd.DataFrame, apply_defaults: bool = True) -> pd.DataFrame:
    default_varieties = [
        'BQ312', 'H2015', 'H5706', 'H577TRIAL', 'MISCTRIAL555', 'MIX565', 'UNCODED',
        'SV0599', 'H1994', 'BP48', 'LS0204', 'H1311', 'H1657', 'N6459', 'N6460',
        'SSA6377', 'UNCODEDOTHER991', 'BP93', 'HYPEEL108', 'H1161', 'N6407', 'N6485',
        'BP60', 'SSA262', 'BP34', 'SSA198', 'H1901', 'UG3817', 'UG10217', 'SVTM9022'
    ]
    df = _ensure_ppb_source(df)
    if "PPB_original" not in df.columns:
        df["PPB_original"] = df["PPB"]

    # 1) Map everything to floats where possible
    mapped = df["PPB"].apply(assign_ppb_value_only)

    # 2) Update if (a) it was NA or (b) it was a descriptor string
    ppb_keys = {"THIN", "INTER", "THICK"}
    was_na = df["PPB"].isna()
    was_descriptor = df["PPB"].apply(lambda x: isinstance(x, str) and x.strip() in ppb_keys)

    update_mask = mapped.notna() & (was_na | was_descriptor)
    df.loc[update_mask, "PPB"] = mapped[update_mask]
    df.loc[update_mask, "PPB_source"] = "descriptor_or_numeric"

    # 3) Defaults for known varieties still missing PPB
    mask_defaults = apply_defaults & df["PPB"].isna() & df["Variety"].isin(default_varieties)
    df.loc[mask_defaults, "PPB"] = 3.10
    df.loc[mask_defaults, "PPB_source"] = "default_list"

    return df

# def impute_ppb_from_brix(df_merged: pd.DataFrame, final_df: pd.DataFrame) -> pd.DataFrame:
#     """
#     Impute missing PPB in df_merged using BRIX_from_final_df from final_df.
#     Also apply known manual PPB overrides automatically via a dictionary.
#     """
#     # Step 1: Use BRIX to fill missing PPB
#     ppb_nan_df = df_merged[df_merged["PPB"].isna()].copy()
#     ppb_filled_preview = ppb_nan_df.merge(
#         final_df[["VARIETY", "BRIX"]],
#         left_on="Variety", right_on="VARIETY", how="left"
#     ).rename(columns={"BRIX": "BRIX_from_final_df"})

#     for _, row in ppb_filled_preview.iterrows():
#         variety = row["Variety"]
#         if pd.isna(row["PPB"]) and pd.notna(row["BRIX_from_final_df"]):
#             df_merged.loc[
#                 (df_merged["Variety"] == variety) & (df_merged["PPB"].isna()),
#                 "PPB"
#             ] = row["BRIX_from_final_df"]

#     # Step 2: Apply known manual PPB corrections
#     manual_ppb_overrides = {
#         "HM9174": 4.86,
#         # Add more as needed
#     }

#     for variety, ppb_value in manual_ppb_overrides.items():
#         df_merged.loc[df_merged["Variety"] == variety, "PPB"] = ppb_value

#     return df_merged

# # --- ver 2
# def impute_ppb_from_brix(df_merged: pd.DataFrame, final_df: pd.DataFrame) -> pd.DataFrame:
#     df_merged = _ensure_ppb_source(df_merged)

#     # Step 1: Use BRIX to fill missing PPB
#     ppb_nan_df = df_merged[df_merged["PPB"].isna()].copy()
#     ppb_filled_preview = ppb_nan_df.merge(
#         final_df[["VARIETY", "BRIX"]],
#         left_on="Variety", right_on="VARIETY", how="left"
#     ).rename(columns={"BRIX": "BRIX_from_final_df"})

#     # materialize the fill (vectorized)
#     fill_map = ppb_filled_preview.set_index("Variety")["BRIX_from_final_df"]
#     idx = df_merged["Variety"].isin(fill_map.index) & df_merged["PPB"].isna() & fill_map[df_merged["Variety"]].notna().values
#     df_merged.loc[idx, "PPB"] = fill_map[df_merged.loc[idx, "Variety"]].values
#     df_merged.loc[idx, "PPB_source"] = "from_BRIX"

#     # Step 2: Manual overrides
#     manual_ppb_overrides = {
#         "HM9174": 4.86,
#         # Add more as needed
#     }
#     for variety, ppb_value in manual_ppb_overrides.items():
#         hit = df_merged["Variety"] == variety
#         if hit.any():
#             df_merged.loc[hit, "PPB"] = ppb_value
#             df_merged.loc[hit, "PPB_source"] = "manual_override"

#     return df_merged

# # -- ver 3
# def impute_ppb_from_visc(df_merged: pd.DataFrame, final_df: pd.DataFrame) -> pd.DataFrame:
#     # make sure the provenance column exists
#     df_merged = _ensure_ppb_source(df_merged)

#     # --- Normalize keys on BOTH sides exactly the same ---
#     # df_merged already has "Variety" normalized earlier; re-normalize to be safe:
#     df_merged["Variety"] = (
#         df_merged["Variety"].astype(str).str.replace(" ", "", regex=False).str.upper()
#     )

#     # Build a VISC lookup with the same normalization
#     final_norm = final_df.copy()
#     final_norm["VARIETY"] = (
#         final_norm["VARIETY"].astype(str).str.replace(" ", "", regex=False).str.upper()
#     )
#     # Some rows might not have VISC; drop those for a cleaner map
#     fill_map = final_norm.set_index("VARIETY")["VISC"]

#     # --- Safe alignment: use .map instead of label indexing ---
#     # This produces a Series aligned to df_merged.index with NaN for missing keys
#     visc_from_map = df_merged["Variety"].map(fill_map)

#     # Fill only where PPB is NaN and we have a VISC value
#     idx = df_merged["PPB"].isna() & visc_from_map.notna()
#     df_merged.loc[idx, "PPB"] = visc_from_map.loc[idx].values
#     df_merged.loc[idx, "PPB_source"] = "from_VISC"

#     # --- Manual overrides (if any) ---
#     manual_ppb_overrides = {
#         "HM9174": 4.86,
#         # add more overrides here as needed
#     }
#     for variety, ppb_value in manual_ppb_overrides.items():
#         hit = df_merged["Variety"] == variety
#         if hit.any():
#             df_merged.loc[hit, "PPB"] = ppb_value
#             df_merged.loc[hit, "PPB_source"] = "manual_override"

#     # Optional: write a quick coverage report to help debug future misses
#     try:
#         # varieties that still lack PPB and also have no VISC in map
#         still_nan = df_merged["PPB"].isna()
#         missing_in_map = df_merged.loc[still_nan, "Variety"].dropna().unique()
#         pd.DataFrame({"missing_varieties_for_VISC": sorted(missing_in_map)}).to_csv(
#             "outputs/debug_missing_varieties_for_visc_map.csv", index=False
#         )
#     except Exception:
#         pass

#     return df_merged

# -- ver 4
def impute_ppb_from_visc(df_merged: pd.DataFrame, final_df: pd.DataFrame) -> pd.DataFrame:
    # ensure PPB_source exists (and optionally PPB)
    df_merged = _ensure_ppb_source(df_merged)
    if "PPB" not in df_merged.columns:
        df_merged["PPB"] = pd.NA

    # --- Normalize join keys consistently, but preserve NaNs instead of "nan"
    def _norm_key(s: pd.Series) -> pd.Series:
        s2 = s.astype("string")  # pandas NA-aware string dtype
        s2 = s2.str.normalize("NFKD")  # handle accents
        s2 = s2.str.replace(r"[\s\-_/]", "", regex=True).str.upper()
        return s2

    df_merged["Variety_norm"] = _norm_key(df_merged["Variety"])
    final_norm = final_df.copy()
    final_norm["VARIETY_norm"] = _norm_key(final_norm["VARIETY"])

    # --- Build a clean VISC map: drop rows with NaN VISC and dedupe keys
    # choose "last" to let most recent row win; adjust as needed
    visc_map_src = (
        final_norm
        .loc[final_norm["VISC"].notna(), ["VARIETY_norm", "VISC"]]
        .drop_duplicates(subset=["VARIETY_norm"], keep="last")
        .set_index("VARIETY_norm")["VISC"]
    )

    # --- Ensure numeric types (silently coerce)
    visc_map_src = pd.to_numeric(visc_map_src, errors="coerce")
    df_merged["PPB"] = pd.to_numeric(df_merged["PPB"], errors="coerce")

    # --- Safe alignment fill
    visc_from_map = df_merged["Variety_norm"].map(visc_map_src)

    # Fill ONLY where PPB is missing (Agseed values won't be touched)
    idx = df_merged["PPB"].isna() & visc_from_map.notna()
    df_merged.loc[idx, "PPB"] = visc_from_map.loc[idx].to_numpy()
    df_merged.loc[idx, "PPB_source"] = "tslseed_visc"
    if "VISC_original" in final_norm.columns:
        label_map = final_norm.drop_duplicates("VARIETY_norm", keep="last").set_index("VARIETY_norm")["VISC_original"]
        df_merged.loc[idx, "TSL_VISC_original"] = df_merged.loc[idx, "Variety_norm"].map(label_map)

    # Manual overrides: DO NOT override Agseed
    manual_ppb_overrides = {"HM9174": 4.86}
    manual_norm = { _norm_key(pd.Series([k])).iloc[0]: v for k, v in manual_ppb_overrides.items() }
    hit_override = (
        df_merged["Variety_norm"].isin(manual_norm.keys())
        & df_merged["PPB_source"].ne("agseed")           # protect Agseed
    )
    if hit_override.any():
        df_merged.loc[hit_override, "PPB"] = (
            df_merged.loc[hit_override, "Variety_norm"].map(manual_norm).to_numpy()
        )
        df_merged.loc[hit_override, "PPB_source"] = "manual_override"

    # --- Coverage report: who still lacks PPB, and whether they lacked VISC
    try:
        import os
        os.makedirs("outputs", exist_ok=True)
        still_nan = df_merged["PPB"].isna()
        report = pd.DataFrame({
            "Variety_original": df_merged.loc[still_nan, "Variety"],
            "Variety_norm": df_merged.loc[still_nan, "Variety_norm"],
            "had_VISC_in_map": df_merged.loc[still_nan, "Variety_norm"].map(visc_map_src.notna()).fillna(False).astype(bool),
        }).drop_duplicates().sort_values(["had_VISC_in_map", "Variety_norm"])
        report.to_csv("outputs/debug_missing_ppb_vs_visc_map.csv", index=False)
    except Exception:
        pass

    # clean up if you don't want the helper column kept
    df_merged.drop(columns=["Variety_norm"], inplace=True, errors="ignore")

    return df_merged


# ========== PART 4: MERGING WITH EXISTING DATA ==========

# # -- ver 1
# def merge_ppb_with_combined_df(final_df: pd.DataFrame, combined_df: pd.DataFrame) -> pd.DataFrame:
#     """
#     Merge cleaned PPB values with the variety-load dataframe using standardized names.
#     """
#     df_ppb = final_df[["VARIETY", "PPB"]].copy()
#     df_ppb.columns = ["Variety", "PPB"]
#     df_ppb["Variety"] = df_ppb["Variety"].str.replace(" ", "", regex=False).str.upper()
#     combined_df["Variety"] = combined_df["Variety"].str.replace(" ", "", regex=False).str.upper()
#     return combined_df.merge(df_ppb, on="Variety", how="left")

# # -- ver 2
# def merge_ppb_with_combined_df(final_df: pd.DataFrame, combined_df: pd.DataFrame) -> pd.DataFrame:
#     df_ppb = final_df[["VARIETY", "PPB"]].copy()
#     df_ppb.columns = ["Variety", "PPB"]
#     df_ppb["Variety"] = df_ppb["Variety"].str.replace(" ", "", regex=False).str.upper()
#     combined_df["Variety"] = combined_df["Variety"].str.replace(" ", "", regex=False).str.upper()
#     merged = combined_df.merge(df_ppb, on="Variety", how="left")
#     merged = _ensure_ppb_source(merged)
#     return merged

def merge_ppb_with_combined_df(final_df: pd.DataFrame, combined_df: pd.DataFrame) -> pd.DataFrame:
    df_ppb = final_df[["VARIETY", "PPB"]].copy()
    df_ppb.columns = ["Variety", "PPB"]
    df_ppb["Variety"] = df_ppb["Variety"].str.replace(" ", "", regex=False).str.upper()
    combined_df["Variety"] = combined_df["Variety"].str.replace(" ", "", regex=False).str.upper()
    merged = combined_df.merge(df_ppb, on="Variety", how="left")
    merged = _ensure_ppb_source(merged)
    # New: lock in Agseed provenance when PPB exists after the merge
    merged.loc[merged["PPB"].notna(), "PPB_source"] = "agseed"
    return merged

# ========== PART 5: FINAL AGGREGATION LOGIC FOR TONNAGE ==========

def reorder_columns(df: pd.DataFrame, move_col: str = "Tons", before_col: str = "Avg_Worm") -> pd.DataFrame:
    """
    Reorders `df` to place `move_col` before `before_col`, if both exist.
    """
    cols = df.columns.tolist()
    if move_col in cols and before_col in cols:
        cols.remove(move_col)
        idx = cols.index(before_col)
        cols.insert(idx, move_col)
        df = df[cols]
    return df

def compute_paste_peeled_tonnage(df_merged: pd.DataFrame, df_new: pd.DataFrame) -> pd.DataFrame:
    """
    For each county, calculate Paste and Peeled Tons using PPB < 4 or >= 4.
    Final columns are added to df_new and returned.
    """
    # Step 1: Ensure column names are consistent
    df_new["County"] = df_new["County"].str.strip().str.upper()
    df_merged["County"] = df_merged["County"].str.strip().str.upper()

    # Step 2: Compute total #Loads per county
    county_total_loads = df_merged.groupby("County")["#Loads"].sum().to_dict()

    # Step 3: Map G - Accepted_Overall from df_new
    g_accepted_map = df_new.set_index("County")["G - Accepted_Overall"].to_dict()

    # Step 4: Compute Tons column row-wise
    def compute_tons(row):
        county = row["County"]
        loads = row["#Loads"]
        g_accepted = g_accepted_map.get(county, np.nan)
        total_loads = county_total_loads.get(county, np.nan)
        return round(loads * g_accepted / total_loads, 2) if pd.notna(g_accepted) and total_loads > 0 else np.nan

    df_merged["Tons"] = df_merged.apply(compute_tons, axis=1)

    # Step 5: Reorder columns to place "Tons" before "Avg_Worm"
    df_merged = reorder_columns(df_merged)

    results = []
    for county in df_merged["County"].unique():
        county_df = df_merged[df_merged["County"] == county]
        total_loads = county_df["#Loads"].sum()

        # Filter by PPB for Paste and Peeled
        ppb_numeric = pd.to_numeric(county_df["PPB"], errors="coerce")
        paste_df = county_df[ppb_numeric < 4]
        peeled_df = county_df[ppb_numeric >= 4]

        paste_loads = paste_df["#Loads"].sum()
        peeled_loads = peeled_df["#Loads"].sum()

        g_accepted = g_accepted_map.get(county, np.nan)

        # Calculate scaled tons
        # Preserve precision through allocation; round only reported outputs.
        paste_tons = paste_df["#Loads"].sum() * g_accepted / total_loads if pd.notna(g_accepted) and total_loads > 0 else np.nan
        peeled_tons = peeled_df["#Loads"].sum() * g_accepted / total_loads if pd.notna(g_accepted) and total_loads > 0 else np.nan

        results.append({
            "County": county,
            "Paste_Loads": paste_loads,
            "Paste_Tons": paste_tons,
            "Peeled_Loads": peeled_loads,
            "Peeled_Tons": peeled_tons,
            "Total_Loads": paste_loads + peeled_loads
        })

    # Step 4: Convert to DataFrame
    df_summary = pd.DataFrame(results)
    
    # Step 5: Ensure County names are aligned
    df_new["County"] = df_new["County"].str.strip().str.upper()
    df_summary["County"] = df_summary["County"].str.strip().str.upper()

    # Step 6: Merge summary into df_new by County
    df_new = df_new.merge(
        df_summary[["County", "Paste_Tons", "Peeled_Tons"]],
        on="County",
        how="left"
    )

    # Step 7: Rename columns to match description
    df_new = df_new.rename(columns={
        "Paste_Tons": "Tomatoes + PEM_Tomatoes for Paste",
        "Peeled_Tons": "Tomatoes + PEM_Tomatoes for Peeled"
    })

    return df_new

def calculate_paste_or_peeled_with_pem(df,
                              tons_col="Tomatoes + PEM_Tomatoes for Paste",
                              result_col="Tomatoes - (PEM + Soil)_Tomatoes for Paste",
                              percent_col="Tons tomatoes %_Overall"):
    """
    Calculates 'Tomatoes - (PEM + Soil)_Tomatoes for Paste' as:
        result_col = washed_mass * gross_branch_mass / accepted_mass

    Args:
        df (pd.DataFrame): Input DataFrame
        percent_col (str): Legacy argument, unused; rounded percentages are not inputs.
        tons_col (str): Name of column with tons (e.g. "Tomatoes + PEM_Tomatoes for Paste")
        result_col (str): Name of new column to store result

    Returns:
        pd.DataFrame: DataFrame with new column added
    """
    # Allocate the already calculated washed mass, not a rounded percentage.
    # percent_col is retained for caller compatibility but intentionally unused.
    accepted = pd.to_numeric(df["G - Accepted_Overall"], errors="raise")
    washed = pd.to_numeric(df["tons_Overall_L - Washed tomatoes (Calculated)"], errors="raise")
    gross = pd.to_numeric(df[tons_col], errors="raise")
    if ((accepted < 0) | (washed < 0) | (gross < 0)).any():
        raise ValueError("Negative mass in washed allocation")
    if ((accepted == 0) & ((washed > 0) | (gross > 0))).any():
        raise ValueError("Positive allocation with zero accepted mass")
    df[result_col] = washed * gross / accepted.where(accepted != 0)
    zero = accepted.eq(0) & washed.eq(0) & gross.eq(0)
    df.loc[zero, result_col] = 0.0
    return df

# ========== PART 6: UTILITY FUNCTION ==========

def validate_ppb_for_varieties(df_merged: pd.DataFrame, varieties_to_check: list):
    """
    Print varieties from a specified list that have valid vs. invalid/missing PPB values.
    """
    def is_valid_numeric(val):
        try:
            return not np.isnan(float(val))
        except (ValueError, TypeError):
            return False

    subset_df = df_merged[df_merged["Variety"].isin(varieties_to_check)].copy()
    subset_df["PPB_is_numeric"] = subset_df["PPB"].apply(is_valid_numeric)

    ppb_numeric = subset_df[subset_df["PPB_is_numeric"]]
    ppb_non_numeric = subset_df[~subset_df["PPB_is_numeric"]]

    print("✅ Varieties with valid numeric PPB:")
    print(ppb_numeric["Variety"].drop_duplicates().tolist())

    print("\n❌ Varieties with non-numeric or missing PPB:")
    print(ppb_non_numeric["Variety"].drop_duplicates().tolist())

def analyze_ppb_nan(df_merged: pd.DataFrame, verbose: bool = True):
    """
    Analyze rows in df_merged where 'PPB' is NaN.

    Returns:
        - ppb_nan_rows: DataFrame of rows with NaN in PPB
        - varieties_with_nan_ppb_ordered: List of unique Variety names with NaN PPB (preserving order)
        - matches_in_df_merged: DataFrame with matching Variety names found in df_merged
        - ppb_not_nan_rows: DataFrame of rows where PPB is not NaN
    """
    ppb_nan_rows = df_merged[df_merged["PPB"].isna()]
    varieties_with_nan_ppb = ppb_nan_rows["Variety"].dropna()
    varieties_with_nan_ppb_ordered = varieties_with_nan_ppb.loc[~varieties_with_nan_ppb.duplicated()].tolist()
    unique_nan_varieties = varieties_with_nan_ppb.unique()
    matches_in_df_merged = df_merged[df_merged["Variety"].isin(unique_nan_varieties)]
    ppb_not_nan_rows = df_merged[~df_merged["PPB"].isna()]

    if verbose:
        print("Rows where PPB is NaN:")
        print(ppb_nan_rows)
        print("\nOrdered unique Variety names with NaN PPB:")
        print(varieties_with_nan_ppb_ordered)
        print("\nMatching Variety rows in df_merged:")
        print(matches_in_df_merged)
        print("\nRows where PPB is NOT NaN:")
        print(ppb_not_nan_rows)

    return ppb_nan_rows, varieties_with_nan_ppb_ordered, matches_in_df_merged, ppb_not_nan_rows

def reorder_dataframe_columns(df, desired_columns):
    """
    Reorders the columns of the DataFrame to match the given desired_columns list.
    All columns in desired_columns must exist in df.

    Args:
        df (pd.DataFrame): The DataFrame to reorder.
        desired_columns (list): List of column names in the desired order.

    Returns:
        pd.DataFrame: Reordered DataFrame.

    Raises:
        ValueError: If any of the desired_columns are missing in the DataFrame.
    """
    missing = [col for col in desired_columns if col not in df.columns]
    if missing:
        raise ValueError(f"The following columns are missing from the DataFrame: {missing}")
    
    return df[desired_columns]

# ========== PART 7: RUNNER FUNCTION ==========

def run_agseed_and_tslseed_extraction(year: int = 2022, debug: bool = False):
    """
    Full pipeline runner for variety guide extraction + tonnage computation.
    Modify `image_files`, `combined_df_path`, and `df_new_path` based on year.
    """

    # === For Agseed
    agseed_input_file = "data/2022/2022_Variety_Guide.pdf"  # or "image.jpg"
    agseed_csv_paths = [f"output_tables/table_page_{i}.csv" for i in range(2, 5)]
    agseed_columns = ["VARIETY", "DIS/RES", "DAYS", "ATTRIBUTES", "VINE SIZE", "LOADS", "BRIX", "BRIX", "PPB", "USE"]
    # === For TSLseed
    image_files = [f"data/{year}/table {i}.jpg" for i in range(1, 8)]
    tslseed_csv_paths = [f"output_tables/table {i}_table.csv" for i in range(1, 8)]
    tslseed_columns = ["VARIETY", "DTM", "COMPANY", "DIS TOL", "PLANT SIZE", "BRIX", "VISC", "SERUM", "PROCESSOR USE"]

    combined_df = pd.read_csv(f"outputs/combined_variety_ytd_standardized.csv")

    # === Agseed ===
    # Step 1. Use OCR to recognize tables in agseed pdf
    # process_file(agseed_input_file)
    # Step 2. Aggregate information from agseed together in ond dataframe
    if year == 2022:
        from verified_agseed import load_verified_agseed
        ag_seed_final_df = load_verified_agseed("data/2022/agseed_2022_verified.csv", 2022)
    else:
        ag_seed_final_df = clean_variety_csvs(agseed_csv_paths, agseed_columns)
    # Step 3. Merge PPB values into df_main on 'VARIETY'
    df_merged = merge_ppb_with_combined_df(ag_seed_final_df, combined_df)

    # 🎯 SNAPSHOT 1: after merge (original/backfilled PPB only)
    df_merged.to_csv(f"{DEBUG_DIR}/debug_ppb_after_merge.csv", index=False)

    # Optional: Debug the missing PPB values
    if debug:
        varieties_to_check = [
            'H2015', 'UNCODED', 'H5706', 'BOS6848', 'DRI0319', 'H577TRIAL', 'MISCTRIAL555', 
            'MIX565', 'BP49', 'NB169', 'CXD187', 'E247', 'SV0599', 'BOS0811', 'H1994', 
            'BOS4680', 'BOS5341', 'BOS6845', 'SV8011', 'BOS8131', 'BOS8422', 'BOS8423', 
            'HM9174', 'HM627849', 'HM628507', 'HM628512', 'BOS4565', 'BP48', 'LS0204', 
            'H1311', 'H1657', 'N6459', 'N6460', 'HARRIS MORAN9905', 'SSA6377', 'BP93', 
            'HYPEEL108', 'H1161', 'N6407', 'N6485', 'BP58', 'BP60', 'SSA262', 'BP34', 'BP42', 
            'SSA198', 'BQ312', 'H1901', 'UG3817', 'SVTM9022', 'UG10217'
        ]
        validate_ppb_for_varieties(df_merged, varieties_to_check)
    print("\n📊 Additional Debug: Analyzing NaN PPB entries...")
    analyze_ppb_nan(df_merged, verbose=True)
    # Step 4. Apply the PPB string -> numeric value mapping to the dataframe
    df_merged = analyze_and_assign_missing_ppb(df_merged, apply_defaults=False)

    # 🎯 SNAPSHOT 2: after descriptor→float + defaults
    df_merged.to_csv(f"{DEBUG_DIR}/debug_ppb_after_descriptors.csv", index=False)

    # === TSLseed ===
    # Step 1. Use OCR to recognize tables in tslseed images
    # extract_tables_from_images(image_files)
    tslseed_final_df = clean_variety_csvs(tslseed_csv_paths, tslseed_columns)
    # Step 2. Unify varieties' names in tslseed
    tslseed_final_df["VARIETY"] = tslseed_final_df["VARIETY"].str.replace(" ", "", regex=False).str.replace(r"[O@]+$", "", regex=True) # for tslseed
    tslseed_final_df["VISC"] = tslseed_final_df["VISC"].str.replace("P!41", "Thick", regex=False).str.replace("TPhyk", "Thick", regex=False) # OCR wired detections

    # tslseed_final_df["BRIX"] = tslseed_final_df["BRIX"].apply(lambda val: 4.86 if val == "Low" else 3.97 if val == "Medium" else 3.10 if val == "High" else val)
    # Correct: use VISC instead of BRIX
    tslseed_final_df["VISC_original"] = tslseed_final_df["VISC"]
    tslseed_final_df["VISC"] = tslseed_final_df["VISC"].apply(lambda val: 4.86 if val == "Thin" else 3.97 if val == "Medium" else 3.10 if val == "Thick" else val)
    
    # Optional: Debug
    # Step: Preview BRIX values for missing PPB
    ppb_nan_df = df_merged[df_merged["PPB"].isna()].copy()
    ppb_filled_preview = ppb_nan_df.merge(
        tslseed_final_df[["VARIETY", "VISC"]],
        left_on="Variety",
        right_on="VARIETY",
        how="left"
    ).rename(columns={"VISC": "VISC_from_tslseed_final_df"})

    print("\n🔎 Preview of VISC values for varieties with missing PPB:")
    print(ppb_filled_preview[["Variety", "PPB", "VISC_from_tslseed_final_df"]])
    # Step 3. Uses BRIX values as a fallback for missing PPB after merging, 
    #         then override for "HM9174" or any variety-specific corrections post-merge.
    df_merged = impute_ppb_from_visc(df_merged, tslseed_final_df)
    df_merged = analyze_and_assign_missing_ppb(df_merged, apply_defaults=True)
    df_merged.to_csv(f"{DEBUG_DIR}/debug_ppb_after_defaults.csv", index=False)

    # 🎯 SNAPSHOT 3: after BRIX + manual overrides
    df_merged.to_csv(f"{DEBUG_DIR}/debug_ppb_after_VISC.csv", index=False)

    # === Calculation Steps ===
    # Step 1. Read in the data for previous stages
    df_new = pd.read_csv(f"outputs/param_mass_balance_{year}_grading_washing.csv")
    # Step 2. Perform the calculation step by step
    df_final = compute_paste_peeled_tonnage(df_merged, df_new)
    # Step 3. Perform sum calculation for the last 'Total' county
    # target columns
    cols_to_sum = ["Tomatoes + PEM_Tomatoes for Paste", "Tomatoes + PEM_Tomatoes for Peeled"]
    # Find the row index where 'County' equals 'Total' (case-insensitive)
    total_row = df_final[df_final["County"].str.lower() == "total"]
    # Sum those columns above the 'Total' row and assign to that row
    if not total_row.empty:
        total_index = total_row.index[0]
        df_final.loc[total_index, cols_to_sum] = df_final.loc[:total_index - 1, cols_to_sum].sum().round(2)
    else:
        print("⚠️ 'Total' row not found in the 'County' column (case-insensitive).")
    # Step 4. Perform calculations for Tomatoes - (PEM + Soil) for Paste and Peeled
    df_final = calculate_paste_or_peeled_with_pem(df=df_final, 
                                                  tons_col='Tomatoes + PEM_Tomatoes for Paste',
                                                  result_col="Tomatoes - (PEM + Soil)_Tomatoes for Paste") # Paste
    df_final = calculate_paste_or_peeled_with_pem(df=df_final, 
                                                  tons_col='Tomatoes + PEM_Tomatoes for Peeled',
                                                  result_col="Tomatoes - (PEM + Soil)_Tomatoes for Peeled")
    # Step 5. Reorder all of the columns
    columns = [
        "County",
        "A - Planted (NASS)_Overall",
        "D - Yield (NASS)_Overall",
        "A - Production (PTAB)_Overall",
        "B - Harvested (Calculated)_Overall",
        "C - Unharvested (Calculated)_Overall",
        "Ct - By-product (BP) 1.1-Unharvested (Calculated)_Overall",
        "F - Rejected_Overall",
        "G - Accepted_Overall",
        "Molded tomatoes (tons)_Overall",
        "Green tomatoes (tons)_Overall",
        "MOT tomatoes (tons)_Overall",
        "K - PEM_Overall",
        "PEM%_Overall",
        "Tons tomatoes %_Overall",
        "tons_Overall_L - Washed tomatoes (Calculated)",
        "tons_Soil_BPNQ",
        "%_Soil_BPNQ",
        "Tomatoes + PEM_Tomatoes for Paste",
        "Tomatoes - (PEM + Soil)_Tomatoes for Paste",
        "Tomatoes + PEM_Tomatoes for Peeled",
        "Tomatoes - (PEM + Soil)_Tomatoes for Peeled"
    ]

    df_final = reorder_dataframe_columns(df_final, columns)

    # Step 6. Save the updated final output including the Sorting Stage
    output_path = f"outputs/param_mass_balance_{year}_grading_washing_PEM.csv"
    df_final.to_csv(output_path, index=False)
    print(f"✅ Final output saved: {output_path}")

# ========== OTHERS ==========

# # A testing function in jupyter notebook
# def get_ppb_for_variety(variety_name, df):
#     result = df[df["VARIETY"].str.contains(variety_name, case=False, na=False)]
#     if not result.empty:
#         return result.iloc[0]["PPB"]
#     return None

# # Example:
# ppb_val = get_ppb_for_variety("HM9174", final_df)
# print("PPB for HM9174:", ppb_val)

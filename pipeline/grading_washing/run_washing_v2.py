# run_washing.py
import os
import glob
import argparse
import re
from datetime import datetime
from washing_processor import merge_grading_data, combine_crop_and_grading
from calculate_stage_Washing_v2 import (
    calculate_pem_columns,
    append_soil_and_washed_columns,
    move_columns_before
)


def find_latest_file(pattern):
    """
    Find the latest file matching the given pattern.
    Returns the most recently modified file, or None if no match.
    """
    matches = glob.glob(pattern)
    if not matches:
        return None
    # Sort by modification time, most recent first
    matches.sort(key=os.path.getmtime, reverse=True)
    return matches[0]


def main(year, output_folder="outputs"):
    # Find latest timestamped files
    crop_pattern = os.path.join(output_folder, f"param_mass_balance_{year}_*.csv")
    mold_pattern = os.path.join(output_folder, f"param_MOLD_grading_{year}_*.csv")
    green_pattern = os.path.join(output_folder, f"param_GREEN_grading_{year}_*.csv")
    mot_pattern = os.path.join(output_folder, f"param_MOT_grading_{year}_*.csv")
    
    # Do not select a previous washing/sorting output as the crop input.
    crop_matches = [p for p in glob.glob(crop_pattern)
                    if re.fullmatch(rf"param_mass_balance_{year}_\d{{8}}_\d{{6}}\.csv", os.path.basename(p))]
    crop_graded_csv = max(crop_matches, key=os.path.getmtime) if crop_matches else None
    mold_csv = find_latest_file(mold_pattern)
    green_csv = find_latest_file(green_pattern)
    mot_csv = find_latest_file(mot_pattern)
    
    # Fallback to non-timestamped files if timestamped versions not found
    if crop_graded_csv is None:
        crop_graded_csv = os.path.join(output_folder, f"param_mass_balance_{year}.csv")
    if mold_csv is None:
        mold_csv = os.path.join(output_folder, f"param_MOLD_grading_{year}.csv")
    if green_csv is None:
        green_csv = os.path.join(output_folder, f"param_GREEN_grading_{year}.csv")
    if mot_csv is None:
        mot_csv = os.path.join(output_folder, f"param_MOT_grading_{year}.csv")
    
    print(f"📄 Using crop_graded: {crop_graded_csv}")
    print(f"📄 Using MOLD: {mold_csv}")
    print(f"📄 Using GREEN: {green_csv}")
    print(f"📄 Using MOT: {mot_csv}")
    
    # Generate output filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_csv = os.path.join(output_folder, f"param_mass_balance_{year}_grading_washing_{timestamp}.csv")

    # Process
    df_grading = merge_grading_data(mold_csv, green_csv, mot_csv)
    df_combined = combine_crop_and_grading(crop_graded_csv, df_grading)
    df_combined = calculate_pem_columns(df_combined)
    df_combined = append_soil_and_washed_columns(df_combined)

    # Reorder columns before saving
    new_cols = [
        "Tons tomatoes %_Overall",
        "tons_Overall_L - Washed tomatoes (Calculated)",
        "tons_Soil_BPNQ"
    ]
    df_combined = move_columns_before(df_combined, new_cols, "%_Soil_BPNQ") # TODO: fix this. somehow not working.

    # Reorder columns to match specification
    desired_order = [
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
        "%_Soil_BPNQ"
    ]

    df_combined = df_combined[[col for col in desired_order if col in df_combined.columns]]

    # Save to CSV
    df_combined.to_csv(output_csv, index=False)
    print(f"✅ Output saved to {output_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run washing stage processing pipeline")
    parser.add_argument("--year", type=str, required=True, help="Year to process (e.g. 2022)")
    parser.add_argument("--output-folder", type=str, default="outputs", help="Folder to save outputs")
    
    args = parser.parse_args()
    main(year=args.year, output_folder=args.output_folder)

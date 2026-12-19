# run_grading.py
import glob
import os
import argparse
import pandas as pd
from datetime import datetime

from calculate_generate_MOLDGrading import generate_mold_grading
from calculate_generate_GREENGrading import generate_green_grading
from calculate_generate_MOTGrading import generate_mot_grading
from calculate_generate_WORMGrading import generate_worm_grading
from grading_processor import (
    create_df_summary,
    extract_totals_from_current_week,
    save_to_csv
)

def main(year, ptab_csv_path=None, ptab_pdf_path=None, output_folder="outputs"):

    # === Set PTAB csv path === #
    if ptab_csv_path is None:
        ptab_csv_path = os.path.join(output_folder, f"extract_PTAB_{year}.csv")

    print(f"📄 PTAB CSV: {ptab_csv_path}")

    # === Set PTAB pdf path === #
    if ptab_pdf_path is None:
        ptab_pdf_path = f"data/{year}/FINAL{year[-2:]}.pdf"

    print(f"📄 PTAB CSV: {ptab_csv_path}")
    print(f"📄 PTAB PDF: {ptab_pdf_path}")

    # Step 1: Load raw PTAB data
    df_ptab = pd.read_csv(ptab_csv_path)
    print(df_ptab)

    # Step 2: Create df_summary and setup some 'Global Variables'
    df_summary = create_df_summary(df_ptab)
    (total_loads, total_accepted, total_rejected,
     total_tonnage, tonnage_accepted, tonnage_rejected) = extract_totals_from_current_week(df_summary, df_ptab)
    
    print("📊 Totals:")
    print(f"  TOTAL_LOADS: {total_loads}")
    print(f"  TOTAL_LOADS_ACCEPTED: {total_accepted}")
    print(f"  TOTAL_LOADS_REJECTED: {total_rejected}")
    print(f"  TOTAL_TONNAGE: {total_tonnage}")
    print(f"  TOTAL_TONNAGE_ACCEPTED: {tonnage_accepted}")
    print(f"  TOTAL_TONNAGE_REJECTED: {tonnage_rejected}")

    # Step 3: Generate MOLD grading
    df_mold = generate_mold_grading(df_summary, ptab_pdf_path, total_tonnage, total_loads, year=year)
    # Preview result in terminal
    print("🔍 Preview of MOLD grading results:")
    print(df_mold.head(10))

    # Step 4: Generate GREEN grading
    df_green = generate_green_grading(df_summary, ptab_pdf_path, total_tonnage, total_loads, year=year)
    # Preview result in terminal
    print("🔍 Preview of GREEN grading results:")
    print(df_green.head(10))

    # Step 5: Generate MOT grading
    df_mot = generate_mot_grading(df_summary, ptab_pdf_path, total_tonnage, total_loads, year=year)
    # Preview result in terminal
    print("🔍 Preview of GREEN grading results:")
    print(df_mot.head(10))

    # Step 6: Generate WORM grading
    df_worm = generate_worm_grading(df_summary, ptab_pdf_path, total_tonnage, total_loads)
    # Preview result in terminal
    print("🔍 Preview of GREEN grading results:")
    print(df_worm.head(10))

    # Step 6: Save
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_MOLD_csv = os.path.join(output_folder, f"param_MOLD_grading_{year}_{timestamp}.csv")
    save_to_csv(df_mold, output_MOLD_csv)
    output_GREEN_csv = os.path.join(output_folder, f"param_GREEN_grading_{year}_{timestamp}.csv")
    save_to_csv(df_green, output_GREEN_csv)
    output_MOT_csv = os.path.join(output_folder, f"param_MOT_grading_{year}_{timestamp}.csv")
    save_to_csv(df_mot, output_MOT_csv)
    output_WORM_csv = os.path.join(output_folder, f"param_WORM_grading_{year}_{timestamp}.csv")
    save_to_csv(df_worm, output_WORM_csv)

    print(f"✅ MOLD grading results saved to: {output_MOLD_csv}")
    print(f"✅ GREEN grading results saved to: {output_GREEN_csv}")
    print(f"✅ MOT grading results saved to: {output_MOT_csv}")
    print(f"✅ WORM grading results saved to: {output_WORM_csv}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run mass balance processing pipeline (Grading Stage) from PTAB data extracted.")
    parser.add_argument("--year", type=str, required=True, help="PTAB report year (e.g. 2023)")
    parser.add_argument("--ptab-csv", type=str, default=None, help="Path to the PTAB CSV report (matches year)")
    parser.add_argument("--ptab-pdf", type=str, default=None, help="Path to the PTAB PDF report (matches year)")
    parser.add_argument("--output-folder", type=str, default="outputs", help="Folder to save outputs")

    args = parser.parse_args()
    main(year=args.year, ptab_csv_path=args.ptab_csv, ptab_pdf_path=args.ptab_pdf, output_folder=args.output_folder)

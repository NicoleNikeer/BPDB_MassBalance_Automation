import glob
import os
import argparse
import pandas as pd
from datetime import datetime
from nass_extractor_v4 import process_nass_pdf, build_target_counties_from_raw_text
from ptab_extractor import process_ptab_pdf
from mass_balance_processor_v5 import (
    locate_after_counties,
    format_county_names_titlecase,
    preprocess_csv,
    add_other_counties_row,
    insert_blank_rows,
    compute_mass_balance,
    correct_other_county_subtotals,
    normalize_planted_based_on_ratio,
    adjust_yield_until_harvested_is_valid,
    recalculate_all_columns,
    fix_negative_counties,
    clear_other_county_detail,
    recalculate_total,
    save_to_csv
)

def find_nass_pdf_path(nass_year, data_root="data"):
    """
    Search for a NASS PDF file in the PTAB year folder under data_root.
    Prefers _rev versions. Handles flexible month prefixes like 04, 05, 06.

    Parameters:
        nass_year (str): e.g. '2024'
        data_root (str): top-level data folder

    Returns:
        str or None: full path to found PDF, or None if not found
    """
    ptab_year = str(int(nass_year) - 1)
    base_folder = os.path.join(data_root, ptab_year)

    pattern_rev = os.path.join(base_folder, f"*{nass_year}*ptom*_rev.pdf")
    pattern_nonrev = os.path.join(base_folder, f"*{nass_year}*ptom*.pdf")

    rev_matches = sorted(glob.glob(pattern_rev))
    nonrev_matches = sorted([f for f in glob.glob(pattern_nonrev) if f not in rev_matches])

    if rev_matches:
        return rev_matches[0]
    elif nonrev_matches:
        return nonrev_matches[0]
    else:
        return None

def main(year, nass_pdf_path=None, ptab_pdf_path=None, output_folder="outputs"):
    # === Adjust year for NASS: it's always one year later than PTAB === #
    nass_year = str(int(year) + 1)

    # === Use dynamic path search === #
    if nass_pdf_path is None:
        nass_pdf_path = find_nass_pdf_path(nass_year)
        if nass_pdf_path is None:
            raise FileNotFoundError(f"No NASS PDF found for year {nass_year} (searched under data/{year})")

    # === Set PTAB path === #
    if ptab_pdf_path is None:
        ptab_pdf_path = f"data/{year}/FINAL{year[-2:]}.pdf"

    print(f"📝 Processing PTAB ({year}) and NASS ({nass_year})")
    print(f"📄 PTAB PDF: {ptab_pdf_path}")
    print(f"📄 NASS PDF: {nass_pdf_path}")

    # Step 1: Extract NASS and PTAB data from pdfs
    target_counties = build_target_counties_from_raw_text(nass_pdf_path, ptab_pdf_path)

    print("target_counties: ", target_counties)

    df_nass, text, subcounties, csv_nass_path = process_nass_pdf(
    pdf_path=nass_pdf_path,
    page_number=1,
    output_folder=output_folder,
    target_counties=target_counties
    )

    df_ptab, csv_ptab_path = process_ptab_pdf(ptab_pdf_path, page_number=1, year=year, output_folder=output_folder)
    print('df_ptab 3: ', df_ptab)

    # Step 2: Preprocess CSVs
    df_ptab = preprocess_csv(csv_ptab_path)
    df_nass = preprocess_csv(csv_nass_path)
    print('df_ptab 2: ', df_ptab)

    # # Step 3: Insert points for other counties
    # after_counties = locate_after_counties(df_ptab, subcounties)
    # print(subcounties)
    # print(after_counties)
    # after_counties = format_county_names_titlecase(after_counties)
    # print(after_counties)
    
    # # Step 4: Add subcounty and 'Other Counties'
    df_ptab = add_other_counties_row(df_ptab, subcounties)
    # df_nass = insert_blank_rows(df_nass, subcounties, after_counties)

    print('df_nass: ', df_nass)
    print('df_ptab 1: ', df_ptab)

    # Step 5: Calculate mass balance
    df_mass = compute_mass_balance(df_nass, df_ptab)
    df_mass = correct_other_county_subtotals(df_mass, subcounties)
    print("1")
    print(df_mass)
    # df_mass = normalize_planted_based_on_ratio(df_mass, subcounties)
    df_mass, log = normalize_planted_based_on_ratio(df_mass, subcounties)
    for county, value in log:
        print(f"🔄 Updated {county}: new planted = {value}")
    print("2")
    print(df_mass)
    df_mass = adjust_yield_until_harvested_is_valid(df_mass, subcounties)
    print("3")
    df_mass = recalculate_all_columns(df_mass)
    print("4")
    df_mass = fix_negative_counties(df_mass, df_nass)
    print("5")
    df_mass = clear_other_county_detail(df_mass)
    print("6")
    df_mass = recalculate_total(df_mass)
    print("7")

    # Step 6: Save
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_csv = os.path.join(output_folder, f"param_mass_balance_{year}_{timestamp}.csv")
    save_to_csv(df_mass, output_csv)

    print("✅ Mass balance completed and saved.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run mass balance processing pipeline from PTAB and NASS reports.")
    parser.add_argument("--year", type=str, required=True, help="PTAB report year (e.g. 2023)")
    parser.add_argument("--nass-pdf", type=str, default=None, help="Path to the NASS PDF report (year - 1)")
    parser.add_argument("--ptab-pdf", type=str, default=None, help="Path to the PTAB PDF report (matches year)")
    parser.add_argument("--output-folder", type=str, default="outputs", help="Folder to save outputs")

    args = parser.parse_args()
    main(year=args.year, nass_pdf_path=args.nass_pdf, ptab_pdf_path=args.ptab_pdf, output_folder=args.output_folder)

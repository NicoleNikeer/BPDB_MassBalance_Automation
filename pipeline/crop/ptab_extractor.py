# ptab_extractor.py

# --- Import Required Libraries --- #
import pdfplumber
import pandas as pd
import re
import os

# --- Function to Extract County Table from PTAB PDF --- #
def extract_ptab_county_table(pdf_path, page_number=1):
    with pdfplumber.open(pdf_path) as pdf:
        text = pdf.pages[page_number].extract_text()

    lines = text.strip().split("\n")

    # Adjust line range based on PTAB layout
    county_data = lines[6:-4]
    county_data.append(lines[-2])  # Append second last line if it contains data

    data = []
    for line in county_data:
        columns = line.split()

        if len(columns) == 14:  # Two-word county name
            county = columns[0] + " " + columns[1]
            columns = [county] + columns[2:]
        elif len(columns) == 13:  # Single-word county name
            county = columns[0]
            columns = [county] + columns[1:]
        else:
            print(f"Skipping line due to unexpected format: {line}")
            continue

        data.append(columns)

    # Define column names
    column_names = [
        "County", "Delivered_Loads", "Delivered_Tonnage", "Board_Rejected_Loads", "Board_Rejected_Tonnage", 
        "Processor_Rejected_Loads", "Processor_Rejected_Tonnage", "Delivered_Loads_YTD", "Delivered_Tonnage_YTD", 
        "Board_Rejected_Loads_YTD", "Board_Rejected_Tonnage_YTD", "Processor_Rejected_Loads_YTD", "Processor_Rejected_Tonnage_YTD"
    ]

    df = pd.DataFrame(data, columns=column_names)
    return df, text


# --- Main Function to Process PDF and Save CSV --- #
# # v1
# def process_ptab_pdf(pdf_path, page_number=1, output_csv=None):
#     df, _ = extract_ptab_county_table(pdf_path, page_number)

#     # If output_csv not provided, generate from year in filename
#     if output_csv is None:
#         # Example: extract year from file like 'PTAB_2022_report.pdf'
#         import os, re
#         basename = os.path.basename(pdf_path)
#         year_match = re.search(r'20\d{2}', basename)
#         year = year_match.group() if year_match else "unknown"
#         output_csv = f"extract_PTAB_{year}.csv"

#     df.to_csv(output_csv, index=False)
#     return df

# v2 (match with nass_extractor.py)
def process_ptab_pdf(pdf_path, page_number=1, year=None, output_folder="."):
    df, _ = extract_ptab_county_table(pdf_path, page_number)

    # If year not provided, generate from year in filename
    if year is None:
        # Example: extract year from file like 'PTAB_2022_report.pdf'
        basename = os.path.basename(pdf_path)
        year_match = re.search(r'20\d{2}', basename)
        year = year_match.group() if year_match else "unknown"
        output_csv = f"extract_PTAB_{year}.csv"
        output_csv_fin = os.path.join(output_folder, output_csv)
    else:
        output_csv = f"extract_PTAB_{year}.csv"
        output_csv_fin = os.path.join(output_folder, output_csv)

    df.to_csv(output_csv_fin, index=False)
    print(f"✅ Saved PTAB CSV to: {output_csv_fin}")

    return df, output_csv_fin
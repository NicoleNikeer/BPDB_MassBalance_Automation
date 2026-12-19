# nass_extractor.py
# make target_counties dynamic

# --- Import Required Libraries --- #
import pdfplumber
import pandas as pd
import re
import os

# --- Global Variable --- #
CA_COUNTY_LIST = [
    "Alameda", "Alpine", "Amador", "Butte", "Calaveras", "Colusa", "Contra Costa", "Del Norte", "El Dorado", "Fresno",
    "Glenn", "Humboldt", "Imperial", "Inyo", "Kern", "Kings", "Lake", "Lassen", "Los Angeles", "Madera", "Marin",
    "Mariposa", "Mendocino", "Merced", "Modoc", "Mono", "Monterey", "Napa", "Nevada", "Orange", "Placer", "Plumas",
    "Riverside", "Sacramento", "San Benito", "San Bernardino", "San Diego", "San Francisco", "San Joaquin",
    "San Luis Obispo", "San Mateo", "Santa Barbara", "Santa Clara", "Santa Cruz", "Shasta", "Sierra", "Siskiyou",
    "Solano", "Sonoma", "Stanislaus", "Sutter", "Tehama", "Trinity", "Tulare", "Tuolumne", "Ventura", "Yolo", "Yuba"
]

# --- Functions --- #
def extract_counties_from_text(text, county_list):
    """
    Find county names from a known list within the provided text.

    Args:
        text (str): The full raw text of a PDF
        county_list (list): List of official county names

    Returns:
        set of str: Detected county names
    """
    found = set()
    for county in county_list:
        if re.search(rf'\b{re.escape(county)}\b', text, flags=re.IGNORECASE):
            found.add(county)
    return found

def build_target_counties_from_raw_text(nass_pdf_path, ptab_pdf_path):
    """
    Builds a combined list of counties appearing in either the NASS or PTAB PDF (raw text).

    Args:
        nass_pdf_path (str): Path to NASS PDF
        ptab_pdf_path (str): Path to PTAB PDF

    Returns:
        list of str: Final ordered county list with 'Other Counties' and 'Total' added at the end
    """
    def read_pdf_text(pdf_path):
        with pdfplumber.open(pdf_path) as pdf:
            return "\n".join(page.extract_text() for page in pdf.pages if page.extract_text())

    text_nass = read_pdf_text(nass_pdf_path)
    text_ptab = read_pdf_text(ptab_pdf_path)

    nass_counties = extract_counties_from_text(text_nass, CA_COUNTY_LIST)
    ptab_counties = extract_counties_from_text(text_ptab, CA_COUNTY_LIST)

    # Union, keep original CA_COUNTY_LIST order
    combined = [c for c in CA_COUNTY_LIST if c in nass_counties or c in ptab_counties]

    # Add totals at the end
    combined += ["Other Counties", "Total"]

    return combined

def is_number(s):
    try:
        float(s)
        return True
    except:
        return False

def clean_and_split_line(line):
    """
    Cleans a table line:
    - Removes trailing footnote digits from county name (e.g. 'Other Counties 2' → 'Other Counties')
    - Detects county name and 5 numeric fields
    - Returns a 6-item list: [County, Area_Planted, Area_Harvested, Yield_per_Acre, Production, Contracted_Acres]
    """
    print("line1: ", line)
    # Remove commas and normalize whitespace
    line = re.sub(r'\s+', ' ', line.replace(',', '').strip())

    print("line2: ", line)
    parts = line.split()
    print("parts: ", parts)
    numeric_indices = [
        i for i, token in enumerate(parts)
        if is_number(token) or re.match(r'^-{2,}$', token) or token.upper() in {'(D)', 'NA', 'N/A'}
    ]
    print("numeric_indices: ", numeric_indices)

    if len(numeric_indices) < 5:
        return None  # skip if less than 5 data fields
    elif len(numeric_indices) > 5:                      # filtering out the superscriptes
        first_num_idx = numeric_indices[1]
    else:
        first_num_idx = numeric_indices[0]

    county_name_idx = numeric_indices[0]
    data_tokens = parts[first_num_idx:first_num_idx+5]
    county_tokens = parts[:county_name_idx]
    county_name = ' '.join(county_tokens)

    # Fill missing values with None if needed
    while len(data_tokens) < 5:
        data_tokens.append(None)

    return [county_name] + data_tokens

def extract_nass_county_table(pdf_path, target_counties, page_number=1):

    columns = ["County", "Area_Planted", "Area_Harvested", "Yield_per_Acre", "Production", "Contracted_Acres"]
    data = []

    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_number]
        lines = page.extract_text().split("\n")

    capture = False
    for line in lines:

        # locate the start of the table
        if not capture:
            for county in target_counties:
                if re.search(rf'\b{re.escape(county)}\b', line):
                    capture = True
                    break
        if not capture:
            continue

        # reaching the end of the table
        if re.search(r'\bTotal\b|\bState Total\b', line, re.IGNORECASE):
            row = clean_and_split_line(line)
            if row:
                data.append(row)
            break  # done with table

        print("line ", line)
        row = clean_and_split_line(line)
        print("row: ", row)
        if row:
            data.append(row)  # Already validated inside the function

    df = pd.DataFrame(data, columns=columns)
    return df, "\n".join(lines)

def extract_crop_year_from_text(text):
    """Extracts the 4-digit crop year from the text."""
    match = re.search(r'(\d{4})\s+Crop', text)
    return match.group(1) if match else None

def extract_subcounties_from_post_table(post_table, target_counties):
    """Scans lines to find first mention of any known counties, then returns those counties."""
    valid_counties = [c for c in target_counties if c not in {"Other Counties", "Total"}]
    for line in post_table:
        matched = [county for county in valid_counties if re.search(rf'\b{re.escape(county)}\b', line, re.IGNORECASE)]
        if matched:
            return matched
    return []

def reorder_df_by_target_counties(df, target_counties):
    """Reorder df based on target_counties list, ignoring case and stripping spaces."""
    df['__order__'] = df['County'].astype(str).str.strip().str.lower().map(
        {c.lower(): i for i, c in enumerate(target_counties)}
    )
    df_sorted = df.sort_values('__order__').drop(columns='__order__').reset_index(drop=True)
    return df_sorted

def extract_footnote_counties(text, df_nass, target_counties):
    """
    Extract subcounties from footnotes and append them to the data frame if missing.

    Args:
        text (str): Full PDF text
        df_nass (pd.DataFrame): NASS table
        target_counties (list): Known county names (including Other Counties, Total)

    Returns:
        year (str), subcounties (list of str)
    """
    # Step 1: Get the crop year
    year = extract_crop_year_from_text(text)

    # Step 2: Get lines after 'Total' or 'State Total'
    lines = text.split('\n')
    post_table = []
    found_total = False
    for line in lines:
        if re.match(r'^\s*(Total|State Total)\b', line, re.IGNORECASE):
            found_total = True
            continue
        if found_total:
            post_table.append(line.strip())

    # Step 3: Try extracting subcounties from post-table lines
    subcounties = extract_subcounties_from_post_table(post_table, target_counties)

    if not subcounties:
        print(f"⚠️ No subcounties found for year {year}")
        return year, []

    # Step 4: Append subcounties to df_nass in the target_counties order
    # Append subcounties if missing
    nass_counties = df_nass['County'].astype(str).str.lower().str.strip().tolist()

    for subcounty in subcounties:
        if subcounty.lower() not in nass_counties:
            print(f"✔️ Appending subcounty: {subcounty}")
            row = pd.Series([subcounty] + [None] * (df_nass.shape[1] - 1), index=df_nass.columns)
            df_nass = pd.concat([df_nass, pd.DataFrame([row])], ignore_index=True)
        else:
            print(f"ℹ️ Already in table: {subcounty}")

    # ✅ Final Step: Sort df_nass based on target_counties order
    df_nass = reorder_df_by_target_counties(df_nass, target_counties)

    return year, subcounties, df_nass

# --- The Main Function --- #
def process_nass_pdf(pdf_path, page_number=1, output_folder="outputs", target_counties=None):
    """
    Wrapper to extract the NASS table and subcounties from a PDF page.
    Saves the result as CSV and returns the table, raw text, subcounties, and path.

    Args:
        pdf_path (str): path to the NASS PDF file
        page_number (int): page index (usually 1 for page 2)
        output_folder (str): where to save CSV

    Returns:
        df_nass (pd.DataFrame)
        text (str)
        subcounties (list of str)
        csv_path (str)
    """
    from pathlib import Path

    df, text = extract_nass_county_table(pdf_path, target_counties, page_number)
    print(df)
    year, subcounties, df_nass = extract_footnote_counties(text, df, target_counties) # adjust df in function

    print(f"📅 First year in table: {year}")
    print(f"📌 Subcounties from footnote: {subcounties}")

    # Output path
    pdf_name = Path(pdf_path).stem
    csv_path = f"{output_folder}/extract_NASS_{year}.csv"

    df_nass.to_csv(csv_path, index=False)
    print(f"✅ Saved NASS CSV to: {csv_path}")

    return df_nass, text, subcounties, csv_path
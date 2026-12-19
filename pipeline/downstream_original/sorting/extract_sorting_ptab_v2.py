import re
from sorting_processor_v2 import extract_county_totals, extract_variety_data

# === Configuration ===
_SORTING_PAGE_MAP = {
    2020: (19, 72),  # pages 20-72 inclusive
    2021: (18, 72),  # pages 19-72 inclusive
    2022: (19, 73),  # pages 20-73 inclusive
    2023: (19, 66),  # pages 20-66 inclusive
}

def _get_sorting_pages(year, default_start=19, default_end=73):
    try:
        return _SORTING_PAGE_MAP[int(year)]
    except Exception:
        return (default_start, default_end)

# Target counties to match in the PTAB report
target_counties = [
    "BUTTE", "COLUSA", "CONTRA COSTA", "FRESNO", "GLENN", "KERN", "KINGS",
    "MADERA", "MERCED", "SACRAMENTO", "SAN BENITO", "SAN JOAQUIN",
    "SANTA CLARA", "SOLANO", "STANISLAUS", "SUTTER", "TULARE", "YOLO"
]

# Match variety names like "199- HM1234"
pattern_variety = re.compile(r"^\d{1,4}-\s*[\w\s,]+$")

# Match YTD lines with statistics
pattern_ytd = re.compile(
    r"YTD\s+[\d,]+\s+([\d,]+)\s+"      # #Loads
    r"[\d.]+\s+"                      # Hue Loads
    r"([\d.]+)\s+"                    # Worm
    r"([\d.]+)\s+"                    # Mold
    r"([\d.]+)\s+"                    # Green
    r"([\d.]+)\s+"                    # MOT
    r"[\d.]+\s+"                      # Hue
    r"[\d.]+\s+"                      # Color
    r"[\d.]+\s+"                      # LU
    r"([\d.]+)"                       # Solids
)

def run_ptab_extraction(year=2022):
    """
    Extracts county totals and detailed per-variety sorting data from the PTAB report.
    Saves them to CSV files under the `outputs/` directory.
    """
    pdf_path = f"data/{year}/FINAL{str(year)[-2:]}.pdf"
    start_page, end_page = _get_sorting_pages(year)

    # Extract YTD county totals
    county_df = extract_county_totals(pdf_path, start_page, end_page)
    county_df.to_csv("outputs/ytd_county_totals.csv", index=False)
    print("✅ County YTD totals saved.")

    # Extract detailed variety-level sorting data
    combined_df = extract_variety_data(
        pdf_path, start_page, end_page,
        target_counties, pattern_variety, pattern_ytd
    )
    combined_df.to_csv("outputs/combined_variety_ytd.csv", index=False)
    print("✅ Detailed variety-level YTD data saved.")

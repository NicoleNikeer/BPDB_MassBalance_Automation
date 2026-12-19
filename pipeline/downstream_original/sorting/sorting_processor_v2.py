import pdfplumber
import pandas as pd
import re
from collections import defaultdict

import os
import pandas as pd
from PIL import Image
import numpy as np

# Initialize OCR model (do this once to reuse)
ocr = None  # Initialize only for image OCR, not for text-based PDF extraction.


def extract_county_totals(pdf_path: str, start_page: int, end_page: int) -> pd.DataFrame:
    """
    Extracts total YTD (Year-To-Date) loads for each county from summary lines in a PDF.

    Args:
        pdf_path (str): Path to the PTAB grading report PDF.
        start_page (int): First page to read (0-indexed).
        end_page (int): Last page to read (exclusive).

    Returns:
        pd.DataFrame: Table with columns ['County', 'YTD_Loads'].
    """
    county_totals = []

    with pdfplumber.open(pdf_path) as pdf:
        for i in range(start_page, end_page):
            page = pdf.pages[i]
            text = page.extract_text()
            if not text:
                continue

            lines = text.splitlines()
            for j, line in enumerate(lines):
                if line.strip().startswith("Total"):
                    match = re.match(r"Total\s+([A-Z\s]+?)\s+Cur Wk", line)
                    if match:
                        county = match.group(1).strip()
                        if j + 1 < len(lines):
                            next_line = lines[j + 1]
                            ytd_match = re.search(r"YTD\s+([\d,]+)", next_line)
                            if ytd_match:
                                ytd_value = int(ytd_match.group(1).replace(",", ""))
                                county_totals.append({
                                    "County": county,
                                    "YTD_Loads": ytd_value
                                })

    return pd.DataFrame(county_totals)


def extract_variety_data(
    pdf_path: str,
    start_page: int,
    end_page: int,
    target_counties: list,
    pattern_variety: re.Pattern,
    pattern_ytd: re.Pattern
) -> pd.DataFrame:
    """
    Extracts detailed sorting statistics (loads, mold, worm, etc.) for each tomato variety by county.

    Args:
        pdf_path (str): PDF file path.
        start_page (int): Starting page number (0-indexed).
        end_page (int): Ending page number (exclusive).
        target_counties (list): List of valid county names to include.
        pattern_variety (re.Pattern): Regex to recognize variety headers.
        pattern_ytd (re.Pattern): Regex to extract YTD stats line.

    Returns:
        pd.DataFrame: Combined table with columns: County, Variety, #Loads, Avg_Worm, Avg_Mold, Avg_Green, Avg_MOT, Avg_Solids
    """
    county_data = defaultdict(list)
    current_county = None
    current_variety = None

    with pdfplumber.open(pdf_path) as pdf:
        for i in range(start_page, end_page):
            page = pdf.pages[i]
            text = page.extract_text()
            if not text:
                continue
            lines = text.splitlines()

            for line in lines:
                line = line.strip()

                if line.startswith("County:"):
                    county = line.replace("County:", "").strip()
                    current_county = county if county in target_counties else None
                    current_variety = None
                    continue

                if line.startswith("Total"):
                    current_variety = None
                    continue

                if "Cur Wk" in line and "-" in line:
                    current_variety = line.split("Cur Wk")[0].strip()
                    continue

                if current_variety and "YTD" in line and current_county:
                    try:
                        tokens = line.replace(",", "").split()
                        if tokens[0] == "YTD" and len(tokens) >= 12:
                            county_data[current_county].append({
                                "Variety": current_variety,
                                "#Loads": int(tokens[1]),
                                "Avg_Worm": float(tokens[3]),
                                "Avg_Mold": float(tokens[4]),
                                "Avg_Green": float(tokens[5]),
                                "Avg_MOT": float(tokens[6]),
                                "Avg_Solids": float(tokens[10])
                            })
                            current_variety = None
                    except Exception as e:
                        print(f"⚠️ Error parsing line: {line}\n{e}")

    return pd.concat(
        [pd.DataFrame(data).assign(County=county) for county, data in county_data.items()],
        ignore_index=True
    ) if county_data else pd.DataFrame()


def convert_variety_name_debug(variety: str, county: str) -> str:
    """
    Applies rule-based transformations to convert raw variety names into standardized codes.

    Args:
        variety (str): Raw variety string (e.g., "123- HZ1234").
        county (str): County name (used for debugging if needed).

    Returns:
        str: Standardized variety name (e.g., "H1234", "HM9174", etc.)
    """
    if pd.isna(variety):
        return variety

    variety = str(variety).strip()
    digits = 0
    name_suffix = ""

    if "-" in variety:
        parts = variety.split("-", 1)
        digits_and_name = parts[1].strip()
        tokens = [part.strip() for part in digits_and_name.split(',')]
        digits = tokens[0]
        name_suffix = tokens[1] if len(tokens) == 2 else ""

    # Special rules based on known patterns
    if "UNCODED OTHER" in variety:
        return "UNCODEDOTHER991"
    if "UNCODED" in variety:
        return "UNCODED"
    if "HZ" in variety or "HEINZ" in variety:
        name_suffix = "H"
    if "HM" in variety or "HARRIS MORAN" in variety:
        name_suffix = "HM"
    if "SUN" in variety:
        name_suffix = "N"
    if variety == "577- HEINZ TRIAL":
        return "H577TRIAL"
    if variety == "555- MISC TRIAL":
        return "MISCTRIAL555"
    if variety == "565- MIX":
        return "MIX565"
    if variety == "319- 0319, DRI":
        return "DRI319"
    if variety == "18- 0811, BOS":
        return "BOS811"
    if variety == "11- 8011, SV":
        return "SV8011TM"
    if variety == "917- 9174, HM":
        return "HM9174"
    if "HMC" in variety:
        name_suffix = "HMC"

    return f"{name_suffix}{digits}"


def standardize_varieties(input_csv: str, output_csv: str) -> None:
    """
    Load raw variety-level CSV, standardize the variety names using known rules,
    and save the cleaned result to a new CSV file.

    Args:
        input_csv (str): Path to the CSV with raw variety names.
        output_csv (str): Output path for the cleaned result.
    """
    df = pd.read_csv(input_csv)
    df["Variety"] = [
        convert_variety_name_debug(row["Variety"], row["County"])
        for _, row in df.iterrows()
    ]

    df.to_csv(output_csv, index=False)
    print(f"✅ Saved standardized varieties to: {output_csv}")

    grouped = df.groupby("County")
    for county, subdf in grouped:
        print(f"\n==== {county} ====")
        print(subdf.head())

    print("\n==== Rows with hyphen in 'Variety' ====")
    print(df[df["Variety"].str.contains("-", na=False)])



def pdf_to_images(pdf_path: str, dpi: int = 300) -> list:
    """Convert PDF pages to image files."""
    from pdf2image import convert_from_path
    print(f"📄 Converting PDF: {pdf_path}")
    images = convert_from_path(pdf_path, dpi=dpi)
    os.makedirs("temp_pages", exist_ok=True)
    paths = []
    for i, img in enumerate(images):
        path = f"temp_pages/page_{i+1}.jpg"
        img.save(path)
        paths.append(path)
    return paths

def extract_text_blocks(image_path: str) -> list:
    """Run OCR on an image file and extract text blocks with coordinates."""
    global ocr
    if ocr is None:
        from paddleocr import PaddleOCR
        ocr = PaddleOCR(use_angle_cls=True, lang='en')
    result = ocr.ocr(image_path, cls=True)
    blocks = []
    for line in result[0]:
        text = line[1][0]
        box = line[0]
        x0, y0 = box[0]
        x1, y1 = box[2]
        mid_y = (y0 + y1) / 2
        blocks.append({"text": text, "x": x0, "y": mid_y})
    return blocks

def group_into_rows(blocks: list, y_thresh: int = 15) -> list:
    """Group text blocks by approximate row based on vertical position."""
    rows = []
    for block in blocks:
        matched = False
        for row in rows:
            if abs(row["y"] - block["y"]) < y_thresh:
                row["items"].append((block["x"], block["text"]))
                matched = True
                break
        if not matched:
            rows.append({"y": block["y"], "items": [(block["x"], block["text"])]})
    return rows

def rows_to_dataframe(rows: list) -> pd.DataFrame:
    """Convert grouped row items to a structured pandas DataFrame."""
    sorted_rows = []
    for row in sorted(rows, key=lambda r: r["y"]):
        texts = [t[1] for t in sorted(row["items"], key=lambda t: t[0])]
        sorted_rows.append(texts)
    return pd.DataFrame(sorted_rows)

# OCR method

import os
import cv2
import pandas as pd
from paddleocr import PaddleOCR
from pdf2image import convert_from_path
from PIL import Image
import numpy as np

# Initialize OCR model once
ocr = PaddleOCR(use_angle_cls=True, lang='en')  # set use_gpu=True if you have GPU

def pdf_to_images(pdf_path):
    print(f"📄 Converting PDF to images: {pdf_path}")
    images = convert_from_path(pdf_path, dpi=300)
    image_paths = []
    os.makedirs("temp_pages", exist_ok=True)
    for i, img in enumerate(images):
        img_path = f"temp_pages/page_{i+1}.jpg"
        img.save(img_path)
        image_paths.append(img_path)
    return image_paths

def extract_text_blocks(image_path):
    image = cv2.imread(image_path)
    print(f"🔍 Running OCR on {image_path}")
    result = ocr.ocr(image_path, cls=True)
    blocks = []
    for line in result[0]:
        text = line[1][0]
        bbox = line[0]
        blocks.append({"text": text, "bbox": bbox})
    return blocks

def try_parse_table(blocks):
    # Naive line-by-line row clustering based on y-coordinates
    rows = []
    for b in blocks:
        x0, y0 = b["bbox"][0]
        x1, y1 = b["bbox"][2]
        mid_y = (y0 + y1) / 2
        text = b["text"]

        # Group by row using y position
        matched = False
        for row in rows:
            if abs(row["y"] - mid_y) < 15:
                row["texts"].append((x0, text))
                matched = True
                break
        if not matched:
            rows.append({"y": mid_y, "texts": [(x0, text)]})

    # Sort and structure
    structured_rows = []
    for row in sorted(rows, key=lambda r: r["y"]):
        sorted_texts = [t[1] for t in sorted(row["texts"], key=lambda t: t[0])]
        structured_rows.append(sorted_texts)

    return pd.DataFrame(structured_rows)

def process_file(file_path):
    is_pdf = file_path.lower().endswith(".pdf")
    image_paths = pdf_to_images(file_path) if is_pdf else [file_path]

    os.makedirs("output_tables", exist_ok=True)

    for idx, image_path in enumerate(image_paths):
        blocks = extract_text_blocks(image_path)
        df = try_parse_table(blocks)

        output_csv = f"output_tables/table_page_{idx+1}.csv"
        df.to_csv(output_csv, index=False)
        print(f"✅ Saved: {output_csv}")

# if __name__ == "__main__":
#     input_file = "data/2022/2022_Variety_Guide.pdf"  # or "image.jpg"
#     process_file(input_file)

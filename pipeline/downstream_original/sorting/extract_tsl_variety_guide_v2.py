# OCR method

import os
import cv2
import pandas as pd
from paddleocr import PaddleOCR
from pdf2image import convert_from_path
from PIL import Image
import numpy as np

# Initialize OCR
ocr = PaddleOCR(use_angle_cls=True, lang='en')  # use_gpu=True if you have CUDA

def pdf_to_images(pdf_path, dpi=300):
    print(f"📄 Converting PDF: {pdf_path}")
    images = convert_from_path(pdf_path, dpi=dpi)
    os.makedirs("temp_pages", exist_ok=True)
    paths = []
    for i, img in enumerate(images):
        path = f"temp_pages/page_{i+1}.jpg"
        img.save(path)
        paths.append(path)
    return paths

def extract_text_blocks(image_path):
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

def group_into_rows(blocks, y_thresh=15):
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

def rows_to_dataframe(rows):
    sorted_rows = []
    for row in sorted(rows, key=lambda r: r["y"]):
        texts = [t[1] for t in sorted(row["items"], key=lambda t: t[0])]
        sorted_rows.append(texts)
    return pd.DataFrame(sorted_rows)

def extract_all_tables(pdf_path):
    image_paths = pdf_to_images(pdf_path)
    os.makedirs("output_tables", exist_ok=True)

    for i, image_path in enumerate(image_paths):
        print(f"🔍 Processing page {i+1}")
        blocks = extract_text_blocks(image_path)
        grouped_rows = group_into_rows(blocks)
        df = rows_to_dataframe(grouped_rows)
        df.to_csv(f"output_tables/page_{i+1}_table.csv", index=False)
        print(f"✅ Saved: output_tables/page_{i+1}_table.csv")

def extract_tables_from_images(image_paths):
    os.makedirs("output_tables", exist_ok=True)

    for i, image_path in enumerate(image_paths):
        print(f"🖼️ Processing image: {image_path}")
        blocks = extract_text_blocks(image_path)
        grouped_rows = group_into_rows(blocks)
        df = rows_to_dataframe(grouped_rows)
        
        base_name = os.path.splitext(os.path.basename(image_path))[0]
        output_path = f"output_tables/{base_name}_table.csv"
        df.to_csv(output_path, index=False)
        print(f"✅ Saved: {output_path}")


# if __name__ == "__main__":
#     extract_all_tables("data/2022/2022 TSL PTOM VARIETY GUIDE.pdf")

# if __name__ == "__main__":
#     # image_files = [
#     #     "data/2022/2022 TSL PTOM VARIETY GUIDE_Table_1.jpg",
#     #     "data/2022/2022 TSL PTOM VARIETY GUIDE_Table_2.jpg",
#     #     "data/2022/2022 TSL PTOM VARIETY GUIDE_Table_3.jpg"
#     # ]

#     image_files = [
#         "data/2022/table 1.jpg",
#         "data/2022/table 2.jpg",
#         "data/2022/table 3.jpg",
#         "data/2022/table 4.jpg",
#         "data/2022/table 5.jpg",
#         "data/2022/table 6.jpg",
#         "data/2022/table 7.jpg"
#     ]
    
#     extract_tables_from_images(image_files)

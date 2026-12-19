import argparse
from extract_sorting_ptab_v2 import run_ptab_extraction
from sorting_processor_v2 import standardize_varieties
from extract_sorting_agseed_and_tslseed_v2 import (
    run_agseed_and_tslseed_extraction
)

import pandas as pd
import numpy as np

def main():
    """
    Main driver to extract and standardize tomato variety sorting data.
    This:
    - Extracts PDF data (county + variety level) and saves it
    - Applies rule-based naming normalization to varieties
    """
    parser = argparse.ArgumentParser(description="Run sorting stage processing pipeline")
    parser.add_argument("--year", type=int, default=2022, help="PTAB report year (e.g. 2022)")
    args = parser.parse_args()

    run_ptab_extraction(year=args.year)
    standardize_varieties(
        input_csv="outputs/combined_variety_ytd.csv",
        output_csv="outputs/combined_variety_ytd_standardized.csv"
    )

    run_agseed_and_tslseed_extraction()


if __name__ == "__main__":
    main()

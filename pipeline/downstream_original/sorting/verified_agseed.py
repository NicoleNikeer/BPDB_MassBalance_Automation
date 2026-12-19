"""Load an explicitly reviewed AgSeeds table without positional OCR backfill."""
import csv
from pathlib import Path
import pandas as pd


def load_verified_agseed(path, guide_year):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f))
    if not rows or any(len(r) != len(rows[0]) for r in rows[1:]):
        raise ValueError('Malformed verified guide row width')
    df = pd.read_csv(path, dtype={'PPB': str, 'VARIETY': str})
    required = {'VARIETY', 'PPB', 'USE', 'guide_year', 'lab_year', 'pdf_page', 'source_sha256'}
    if not required.issubset(df.columns):
        raise ValueError('Verified guide is missing required provenance/columns')
    if df[list(required)].isna().any().any() or not df.guide_year.eq(guide_year).all():
        raise ValueError('Incomplete or wrong-year guide')
    df['VARIETY'] = df.VARIETY.str.replace(' ', '', regex=False).str.upper()
    if df.VARIETY.duplicated().any():
        raise ValueError('Duplicate verified variety')
    numeric = pd.to_numeric(df.PPB, errors='coerce')
    valid = df.PPB.isin(['THIN', 'INTER', 'THICK']) | (numeric.notna() & numeric.gt(0))
    if not valid.all():
        raise ValueError('Invalid PPB: USE labels cannot substitute for PPB')
    return df

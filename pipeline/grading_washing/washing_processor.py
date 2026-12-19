# washing_processor.py

import pandas as pd


def load_and_prepare(csv_path, label):
    df = pd.read_csv(csv_path)
    df = df.iloc[:, [0, -1]].copy()
    df.columns = ["County", label]
    df["County"] = df["County"].str.strip().str.upper()
    df = df[df["County"] != "CURRENT WEEK"]
    return df


def merge_grading_data(mold_csv, green_csv, mot_csv):
    mold_df = load_and_prepare(mold_csv, "Molded tomatoes (tons)")
    green_df = load_and_prepare(green_csv, "Green tomatoes (tons)")
    mot_df = load_and_prepare(mot_csv, "MOT tomatoes (tons)")

    df_merged = mold_df.merge(green_df, on="County", how="outer") \
                       .merge(mot_df, on="County", how="outer")

    total_row = pd.DataFrame({
        "County": ["Total"],
        "Molded tomatoes (tons)": [df_merged["Molded tomatoes (tons)"].sum()],
        "Green tomatoes (tons)": [df_merged["Green tomatoes (tons)"].sum()],
        "MOT tomatoes (tons)": [df_merged["MOT tomatoes (tons)"].sum()]
    })

    df_merged = pd.concat([df_merged, total_row], ignore_index=True)

    df_merged.rename(columns={
        "Molded tomatoes (tons)": "Molded tomatoes (tons)_Overall",
        "Green tomatoes (tons)": "Green tomatoes (tons)_Overall",
        "MOT tomatoes (tons)": "MOT tomatoes (tons)_Overall"
    }, inplace=True)

    return df_merged


def combine_crop_and_grading(crop_csv, grading_df):
    crop_df = pd.read_csv(crop_csv)
    crop_df["County"] = crop_df["County"].str.strip().str.upper()
    grading_df["County"] = grading_df["County"].str.strip().str.upper()

    df_combined = pd.merge(crop_df, grading_df, on="County", how="left")

    tomato_columns = [col for col in grading_df.columns if col != "County"]
    reordered_cols = [col for col in df_combined.columns if col not in tomato_columns] + tomato_columns
    df_combined = df_combined[reordered_cols]

    return df_combined

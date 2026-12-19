from peeled_processing_processor import calculate_peeled_processing, reorder_dataframe_columns
import pandas as pd

def main():
    input_path = "outputs/param_mass_balance_2022_grading_washing_PEM_paste.csv"
    output_path = "outputs/param_mass_balance_2022_grading_washing_PEM_paste_peeled.csv"

    # Load your base DataFrame (already contains columns like 'Tomatoes + PEM_Tomatoes for Paste')
    df = pd.read_csv(input_path)

    # Run paste processing calculations
    df_processed, columns_list = calculate_peeled_processing(df)

    # Reorder the columns
    # Keep all old columns in original order, then append new ones (in defined order)
    reordered_cols = [col for col in df.columns if col not in columns_list] + columns_list
    df_processed = reorder_dataframe_columns(df=df_processed, desired_columns=reordered_cols)

    # Save result
    df_processed.to_csv(output_path, index=False)
    print(f"✅ Paste processing complete. Output saved to: {output_path}")

if __name__ == "__main__":
    main()

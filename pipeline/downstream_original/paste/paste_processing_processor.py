import pandas as pd

def calculate_paste_processing(df,
                                tomatoes_col="Tomatoes + PEM_Tomatoes for Paste",
                                pem_col="K - PEM_Overall",
                                soil_col="tons_Soil_BPNQ"):
    """
    Perform paste processing calculations for each row in the DataFrame.
    Assumes necessary columns exist.

    Returns:
        pd.DataFrame: Original df with new calculated columns.
    """
    # Create a mask for rows to apply calculations (skip OTHER COUNTIES)
    mask = df["County"].str.upper() != "OTHER COUNTIES"

    # Step 1: Pulp_Break
    df["Pulp_Break"] = df["Tomatoes - (PEM + Soil)_Tomatoes for Paste"]

    # Step 2: Juice Extraction
    df["Juice_Juice Extraction (Finisher)"] = df["Pulp_Break"] * (1 - 0.015)
    # Apply constants only where mask is True
    df.loc[mask, "Solids_Juice Extraction (Finisher)"] = 0.05
    df["Juice*Solids_Juice Extraction (Finisher)"] = (
        df["Juice_Juice Extraction (Finisher)"] * df["Solids_Juice Extraction (Finisher)"]
    )

    # Step 3: Pomace and Evaporation
    df["Pomace_By-product 3.1"] = df["Pulp_Break"] - df["Juice_Juice Extraction (Finisher)"]
    df.loc[mask, "Solid Content_Evaporation"] = 0.3
    df["Paste_Evaporation"] = df["Juice*Solids_Juice Extraction (Finisher)"] / df["Solid Content_Evaporation"]

    # Step 4: TWC and Final Outputs
    df["TWC_By-product NQ"] = df["Juice_Juice Extraction (Finisher)"] - df["Paste_Evaporation"]
    df["Cooled Paste_Flash Cooling"] = df["Paste_Evaporation"]
    df["Paste_Filling/Packing"] = df["Cooled Paste_Flash Cooling"]

    # List of new columns
    new_columns = [
        "Pulp_Break",
        "Juice_Juice Extraction (Finisher)",
        "Solids_Juice Extraction (Finisher)",
        "Juice*Solids_Juice Extraction (Finisher)",
        "Pomace_By-product 3.1",
        "Paste_Evaporation",
        "Solid Content_Evaporation",
        "TWC_By-product NQ",
        "Cooled Paste_Flash Cooling",
        "Paste_Filling/Packing"
    ]

    # Round all new columns to 2 decimal places
    df[new_columns] = df[new_columns].round(2)

    return df, new_columns

def reorder_dataframe_columns(df, desired_columns):
    """
    Reorders the columns of the DataFrame to match the given desired_columns list.
    All columns in desired_columns must exist in df.

    Args:
        df (pd.DataFrame): The DataFrame to reorder.
        desired_columns (list): List of column names in the desired order.

    Returns:
        pd.DataFrame: Reordered DataFrame.

    Raises:
        ValueError: If any of the desired_columns are missing in the DataFrame.
    """
    missing = [col for col in desired_columns if col not in df.columns]
    if missing:
        raise ValueError(f"The following columns are missing from the DataFrame: {missing}")
    
    return df[desired_columns]
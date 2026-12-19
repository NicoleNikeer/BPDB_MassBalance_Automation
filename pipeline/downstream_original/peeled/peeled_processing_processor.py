import pandas as pd

def calculate_peeled_processing(df,
                                 tomatoes_col="Tomatoes - (PEM + Soil)_Tomatoes for Peeled",
                                 county_col="County"):
    """
    Perform peeled tomato processing mass balance calculations and return new columns.
    Skips rows where County == 'OTHER COUNTIES'.

    Returns:
        df (pd.DataFrame): Modified DataFrame.
        new_columns (list): List of new columns added.
    """

    mask = df[county_col].str.upper() != "OTHER COUNTIES"

    # Tomatoes after removing PEM + Soil
    df.loc[mask, "Tomatoes_Peeling"] = df.loc[mask, tomatoes_col]

    # Constant
    peeling_losses = 0.295
    df.loc[mask, "Damaged Fruit/Unpeeled tomatoes_By-product 4.2"] = df.loc[mask, "Tomatoes_Peeling"] * peeling_losses
    df.loc[mask, "Peeled Tomatoes_Sorting"] = df.loc[mask, "Tomatoes_Peeling"] - df.loc[mask, "Damaged Fruit/Unpeeled tomatoes_By-product 4.2"]
    df.loc[mask, "Peels_By-product 4.1"] = df.loc[mask, "Peeled Tomatoes_Sorting"] * 0.03
    df.loc[mask, "Whole peeled_Canning"] = df.loc[mask, "Peeled Tomatoes_Sorting"] * 0.005
    df.loc[mask, "Peeled Tomatoes + BP4.3 & 4.3.1"] = (
        df.loc[mask, "Peeled Tomatoes_Sorting"] -
        df.loc[mask, "Peels_By-product 4.1"] -
        df.loc[mask, "Whole peeled_Canning"]
    )
    df.loc[mask, "Diced Tomatoes_Sorting"] = df.loc[mask, "Peeled Tomatoes + BP4.3 & 4.3.1"] * 0.54

    # Constants from TOTAL row
    total_mask = df[county_col].str.upper() == "TOTAL"
    peels_total = df.loc[total_mask, "Peels_By-product 4.1"].values[0]
    tomatoes_peeling_total = df.loc[total_mask, "Tomatoes_Peeling"].values[0]

    if tomatoes_peeling_total == 0:
        ratio = 0
    else:
        ratio = ((35 * peels_total / 65) * 100) / tomatoes_peeling_total / 100

    # Seeds and slurry
    intermediate = df.loc[mask, "Peeled Tomatoes + BP4.3 & 4.3.1"] * 0.46
    df.loc[mask, "Seeds_By-product 4.3.1"] = intermediate * ratio
    df.loc[mask, "Sorted defects + Slurry_By-product 4.3"] = intermediate - df.loc[mask, "Seeds_By-product 4.3.1"]

    # Final stages
    df.loc[mask, "Diced Tomatoes_Pasteurization"] = df.loc[mask, "Diced Tomatoes_Sorting"]
    df.loc[mask, "Diced Tomatoes_Cooling"] = df.loc[mask, "Diced Tomatoes_Pasteurization"]
    df.loc[mask, "Diced Tomatoes_Bulk Diced Packaging"] = df.loc[mask, "Diced Tomatoes_Cooling"]

    new_columns = [
        "Tomatoes_Peeling",
        "Damaged Fruit/Unpeeled tomatoes_By-product 4.2",
        "Peeled Tomatoes_Sorting",
        "Peels_By-product 4.1",
        "Whole peeled_Canning",
        "Peeled Tomatoes + BP4.3 & 4.3.1",
        "Diced Tomatoes_Sorting",
        "Sorted defects + Slurry_By-product 4.3",
        "Seeds_By-product 4.3.1",
        "Diced Tomatoes_Pasteurization",
        "Diced Tomatoes_Cooling",
        "Diced Tomatoes_Bulk Diced Packaging"
    ]

    # Round all new columns
    df.loc[mask, new_columns] = df.loc[mask, new_columns].round(2)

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

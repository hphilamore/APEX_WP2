import pandas as pd
import numpy as np
# from read_excel_data_funcs import *
from datetime import datetime

def reformat_as_year_first(date_value):
    "Reformats date data to year first format YYYY-MM-DD"

    # Convert date value to string
    s = str(date_value).strip()

    # CASE 1 — YYYY-MM-DD, ISO format already
    if isinstance(date_value, (pd.Timestamp, datetime)):
        return date_value.strftime("%Y-%m-%d")              

    # CASE 2 — DD/MM/YYYY, convert to YYYY-MM-DD
    if "/" in s:
        try:
            d = datetime.strptime(s, "%d/%m/%Y")
            return d.strftime("%Y-%m-%d")
        except:
            pass

    # CASE 3 — If it's an Excel serial number
    try:
        serial = float(s)
        base = pd.Timestamp("1899-12-30")
        d = base + pd.to_timedelta(serial, unit="D")
        return d.strftime("%Y-%m-%d")
    except:
        pass

    # FALLBACK — return original string (pd.to_datetime can still handle many)
    return s

def import_excel_data(file_path):
    """
    Imports excel data
    Skips sheets that don't yet have a COD column
    Combines data and time columns into one date-time column
    """

    # A dictionary to store cleaned DataFrames
    data = {}

    # --- Load workbook ---
    xls = pd.ExcelFile(file_path)

    print('N sheets', len(xls.sheet_names))

    # Sheets to import 
    for sheet in xls.sheet_names:

        # skip first sheet
        if sheet.lower() == "info":
            continue  

        # skip reinoculation sheets
        if sheet.lower().startswith("reinoculation"):
            continue  

        print("Now processing:", sheet)

        # Read sheet:
        # header=0   --> use first row as column names
        # skiprows=[1,2]  --> ignore next two heading rows
        df = pd.read_excel(
            file_path,
            sheet_name=sheet,
            header=0,
            skiprows=[1, 2],
            engine="openpyxl",
        )

        # Skip sheets that don't yet have COD column
        if "COD1" not in df.columns:
            continue

        # Rename the resistance column
        df = df.rename(columns={"Resistance": "Resistance kOhms"})

        # --- Combine date + time columns ---
        # Give time and date columns a name 
        date_col = df.columns[0]
        time_col = df.columns[1]

        # Reformat date column
        df[date_col] = df[date_col].apply(reformat_as_year_first)

        try:
            df["datetime"] = pd.to_datetime(
                df[date_col].astype(str) + " " + df[time_col].astype(str)
            )
        except:
            print('problem:', sheet, df[date_col].astype(str) + " " + df[time_col].astype(str))

        
        # Raplace voltage values before the COD spike with NaN in each sheet  
        voltage_cols = extract_mfc_column_names(df)
        cod_cols = [col for col in df.columns if col.startswith("COD")]

        # For each MFC
        for v_col, cod_col in zip(voltage_cols, cod_cols):

                    # Find COD event 
                    cod_idx = df[cod_col].first_valid_index()

                    # Replace voltage values recorded ahead of the COD event with NaN
                    if cod_idx is not None:
                        df.loc[:cod_idx, v_col] = np.nan

        # Drop data containing spike with unknown COD value
        if sheet == "30sec x20_3K 2":
            cutoff = pd.to_datetime("11/04/2025", dayfirst=True)
            df = df[df["datetime"] < cutoff]

        # Drop data containing spike with unknown COD value
        if sheet == "biosensor-anode (30 sec) rec8":
            cutoff = pd.to_datetime("12/08/2024", dayfirst=True)
            df = df[df["datetime"] < cutoff]

        # Drop data containing spike due to change in resistor value during recording
        if sheet == "biosensor-anode (30sec) rec15":
            cutoff = pd.to_datetime("10/02/2025 09:56:54", dayfirst=True)
            df = df[df["datetime"] < cutoff]

        # Drop the original separate date & time columns
        df = df.drop(columns=[date_col, time_col])

        # Store cleaned dataframe under its sheet name
        data[sheet] = df

    # Example showing what's loaded:
    for s in data:
        print(f"\nSheet: {s}")
        print(data[s].head(30))

    return data

def extract_mfc_column_names(all_data):
        column_names = [col for col in all_data.columns if not col.startswith(('COD', 
                                                                       'Resistance kOhms', 
                                                                       'TYE', 
                                                                       'datetime',
                                                                       'Date',
                                                                       'Time')
                                                                     )]
        return column_names


def import_data(file_path):
    """
    Imports raw data from excel file
    Concatenates separate sheets from excel file as continuous time series, 1 column per MFC
    Labels COD events
    Saves processed data as Python pickle file 
    """

    # Import data as multi-sheet data frame 
    data = import_excel_data(file_path)

    # Combine as new single sheet data frame, that concatenates data from all pages ordered chronologically 
    all_data = pd.concat(data.values(), ignore_index=True)

    # Sort by date time
    all_data = all_data.sort_values("datetime").reset_index(drop=True)

    # Get names of columns containing MFC voltage data 
    mfc_column_names = extract_mfc_column_names(all_data)

    # Number of columns containing MFC voltage
    n_mfcs = len(mfc_column_names)
    N = n_mfcs + 1

    # Create column of forward-filled COD values for each MFC
    for n in list(range(1,N)):
        all_data["COD_filled_" + str(n)] = all_data["COD" + str(n)].ffill()
        
    # Create column with event flag (1 at COD measurement points, 0 elsewhere) for each MFC 
    for n in list(range(1,N)):
        all_data["COD_event_" + str(n)] = (~all_data["COD" + str(n)].isna()).astype(int)

    # # Separate into dictionary of indiviudal MFCs time series data frames
    # all_data_separate = separate_mfc_data(all_data, mfc_column_names)

    # Save data
    # df = pd.DataFrame(all_data)
    pd.to_pickle(all_data, "../model_data/all_data.pkl")

    # # # dfs = {name: pd.DataFrame(sheet) for name, sheet in all_data_separate.items()}
    # # pd.to_pickle(all_data_separate, "all_data_separate.pkl")


if __name__ == "__main__":
    import_data("../Biosensor data from the start (13-06-24) until 06-01-25.xlsx")
import pandas as pd
import numpy as np
from read_excel_data import extract_mfc_column_names
# from read_excel_data_funcs import *
import pickle
import matplotlib.pyplot as plt
import matplotlib.dates as mdates


def plot_data(all_data, cols_to_plot, title=None, 
              voltage_peaks=False, show_days=False, 
              show_plot=True):

    n_mfcs = len(cols_to_plot)

    plt.figure(figsize=(16, 6))

    # ----- PRIMARY AXIS: MFC Voltage -----                                                                  
    # Build a colormap for primary-axis columns
    # cmap = cm.get_cmap("gist_rainbow") 
    cmap = plt.colormaps["gist_rainbow"]  
    colors = {col: cmap(i / len(cols_to_plot)) for i, col in enumerate(cols_to_plot)}

    ax1 = plt.gca()

    for col in cols_to_plot:
        ax1.scatter(
            all_data["datetime"],
            all_data[col],
            s=1,
            alpha=0.7,
            color=colors[col],
            label=col
        )

        if isinstance(voltage_peaks, list):

            # Remove None values before plotting 
            voltage_peaks = [v for v in voltage_peaks if v!=None]
 
            # Overlay peaks as points
            plt.scatter(all_data["datetime"].loc[voltage_peaks],
                        all_data[col].loc[voltage_peaks],
                        color="black",
                        marker="o",
                        label="Detected peaks",
                        zorder=3,
                        edgecolor="black", 
                        facecolor="white")

    ax1.set_xlabel("Date–Time")
    ax1.set_ylabel("MFC Voltage (mV)")

    # Set major ticks: every month
    ax1.xaxis.set_major_locator(mdates.MonthLocator())
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))

    if show_days:
        # Minor ticks: every day
        ax1.xaxis.set_minor_locator(mdates.DayLocator(interval=1))
        ax1.xaxis.set_minor_formatter(mdates.DateFormatter('%d'))  # day number
        ax1.tick_params(axis='x', which='minor', labelsize=6, labelrotation=90)

    # Adjust spacing for readability
    ax1.tick_params(axis='x', which='major', pad=10, rotation=45)

    # plt.show()
    # return

    # # ----- SECONDARY AXIS: COD and resistance -----
    ax2 = ax1.twinx()

    # Columns to plot as shaded regions 
    shaded_cols = ["Resistance kOhms"]

    # Include COD values in columns to plot as shaded regions 
    # (when plotting all MFCs, show COD values for MFC1 only in shaded plot) 
    for col in all_data.columns:
        if col.startswith("COD_filled"):
            shaded_cols.append(col)
            break
    
    # Identify gaps in time series
    gap_threshold = pd.Timedelta("10 minutes")
    gaps = all_data["datetime"].diff() > gap_threshold

    # Plot shaded regions
    for col in shaded_cols:

        # Make a copy of data to plot on vertical axis
        y = all_data[col].astype(float).copy()

        # Convert resistance to Ohms for plotting
        if col == "Resistance kOhms":
            y *= 1000

        # Insert NaN where there are gaps in data so shading doesn't cross
        y[gaps] = np.nan

        # Mask invalid values (NaN) so fill_between leaves gaps
        y_masked = np.ma.masked_invalid(y)

        # Set colour 
        c = "red" if col == ("Resistance kOhms") else "blue"

        # Set label 
        l = (
            "Resistance (Ohms)" if col == "Resistance kOhms"
            # else "COD (most recent)" if col == "COD_filled_1"
            else "COD (most recent)" if col.startswith("COD_filled")
            else None
        )

        # Set opacity
        a = 0.1 # if col == "Resistance" else 0.1

        ax2.fill_between(
            all_data["datetime"],
            y_masked,
            step="post",
            alpha=a,
            color=c,
            label=l
        )

    # Plot COD events (when plotting all MFCs, show COD values for MFC1 only) 
    # Find all columns starting with COD 
    cod_cols = [col for col in all_data.columns if col.startswith("COD")]

    # Plot COD events 
    ax2.scatter(all_data["datetime"],
                all_data[cod_cols[0]],
                label = "COD events",
                marker = "*",
                edgecolor="black", 
                facecolor="white")

    ax2.set_ylabel("Resistance (Ohms)\n COD")

    # ----- MERGE LEGENDS -----
    # get handles from both axes
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()


    # place combined legend in top right
    my_legend = plt.legend(h1 + h2, l1 + l2, 
                            loc="center left", 
                            # push legend outside the axis (horizontal value, vertical value)
                            bbox_to_anchor=(1.1, 0.5),   
                            borderaxespad=0
                            )

    # Enlarge legend markers only 
    for handle in my_legend.legend_handles:
        if hasattr(handle, "set_sizes"):     # scatter plots
            handle.set_sizes([50])           # increase legend marker size


    plt.title(title)
    plt.tight_layout()
    plt.savefig(f"../output_data/figs/{title}.png")

    if show_plot:
        plt.show()
    plt.close()

def separate_mfc_data(all_data, mfc_cols):
    """
    Splits data into 12 independent sensor time series.
    Each output DataFrame has:
        datetime, Voltage, Resistance, COD_raw, COD_filled, COD_event
    """

    # A dict to store individual mfc data as pandas data frames 
    sensor_dict = {}

    # Number of columns containing MFC volta
    n_mfcs = len(mfc_cols)
    N = n_mfcs + 1

    for col, n in zip(mfc_cols, list(range(1,N))):

        df = all_data.copy()

        # Store the column name 
        mfc_name = col

        # Rename the selected voltage column
        df = df.rename(columns={col: "Voltage mV"})

        # Keep only the features needed
        # keep_cols = ["datetime", "Voltage", "Resistance", "COD_raw", "COD_filled", "COD_event"]
        keep_cols = ["datetime", "Voltage mV", "Resistance kOhms", "COD" + str(n), "COD_filled_" + str(n), "COD_event_" + str(n)]
        df = df[keep_cols]

        df = df.rename(columns={"COD" + str(n): "COD"})
        df = df.rename(columns={"COD_filled_" + str(n): "COD_filled"})
        df = df.rename(columns={"COD_event_" + str(n): "COD_event"})

        # Change resistance value applied to MFC 6 from 2025-04-28 as it is different from other MFCs
        if mfc_name.startswith("6"):
            # print("MFC 6")

            # Check resistance value before change
            # print(df.loc[df['datetime'] >= '2025-04-28'].head())

            df.loc[df['datetime'] >= '2025-04-28', "Resistance kOhms"] = 1

            # Check resistance value after change
            # print(df.loc[df['datetime'] >= '2025-04-28'].head())

        # Check output looks as it should
        # print('column name ', col)
        # print(df.head(10))

        # Store under the mfc channel name
        sensor_dict[mfc_name] = df

    return sensor_dict

# def extract_features_to_excel(output_file_path=feature_data_file_path):
def extract_and_store_features(input_file_path="../model_data/all_data.pkl", 
                               output_file_name="mfc_features",
                               window_length_hours = 0):
    
    # Load stored data
    all_data = pd.read_pickle(input_file_path)

    # Convert index to date time format
    all_data = all_data.set_index("datetime", drop=False).sort_index()

    # Select date range to work on 
    # all_data = all_data.loc["2024-08-01":"2024-08-28 23:59:59"]

    # View different timesteps included in data
    # time_diffs = all_data.index.to_series().diff()
    # print(time_diffs.head())
    # print(time_diffs.value_counts())

    # Get names of columns containing MFC voltage data
    mfc_column_names = extract_mfc_column_names(all_data)

    # Plot all voltage data
    plot_data(all_data, cols_to_plot=mfc_column_names, 
              title="all MFCs", 
              show_plot=False
              )

    # Separate into dictionary of indiviudal MFCs time series data
    all_mfc_data_separate = separate_mfc_data(all_data, mfc_column_names)

    # ---------------------------------------------------------------
    # Compute/extract parameters for each COD event, for each MFC
    # ---------------------------------------------------------------

    # Dictionary to store computed/extracted parameters
    mfc_features = {
        "COD date time index" : {},
        "Window length (hours)" : {},
        "COD" : {},
        "Resistance kOhms" : {},
        "Vpeak mV": {}, 
        "Ppeak W": {}, 
        "Vfinal mV": {}, 
        "Pfinal W": {}, 
        "Rise time (days)" : {},
        # "Decay slope (V per s)" : {},
        "Energy J": {},
        "Vwindow mV": {},
        "Pwindow W": {},
        "Timewindow": {},       # timestamp for every voltage sample
        "COD_event_window": {},       # 1 before/at peak, 0 after peak
    }

    # Iterate over all MFCs 
    for mfc in all_mfc_data_separate:
        print()
        print(mfc)
        data = all_mfc_data_separate[mfc]

        # Set negative voltage values to 0
        data["Voltage mV"] = data["Voltage mV"].clip(lower=0)

        # Set nan voltage values to 0
        data["Voltage mV"] = data["Voltage mV"].fillna(0)

        # Compute column showing MFC power output
        data['Power W'] = (data["Voltage mV"]/1000)**2 / (data["Resistance kOhms"]*1000)

        for feature in mfc_features:
            mfc_features[feature][mfc] = []

        # ------------------------------------------------------
        # -------- Extract features for each COD event ---------
        # ------------------------------------------------------

        # -------- COD events ---------
        # Get date-time index of COD events 
        cod_events_idx = data.index[data["COD_event"] == 1]
        mfc_features["COD date time index"][mfc] = cod_events_idx

        # Store COD values
        COD_vals = list(data.loc[cod_events_idx, "COD"])
        # mfc_features["COD"][mfc] = list(data.loc[cod_events_idx, "COD"])
        mfc_features["COD"][mfc] = COD_vals

        # -------- Resistance --------
        # Store Resistance value assocaited with each COD event 
        resistance_vals = list(data.loc[cod_events_idx, "Resistance kOhms"])
        mfc_features["Resistance kOhms"][mfc] = resistance_vals

        # Arrays to store index of voltage peaks for each COD event
        voltage_peaks_idx = []
        
        # Get window of data following each COD event
        # for i in range(len(cod_events_idx)):
        for i, j in zip(range(len(cod_events_idx)), COD_vals):
            start = cod_events_idx[i]
            print(mfc, "COD=", j)
            # print("start", start)

            # Set end of window
            if window_length_hours > 0:
                # Find closest data point to desired window length
                end_actual = start + pd.Timedelta(hours=window_length_hours)
                end = data.index.asof(end_actual)

                mask = (data.index >= start) & (data.index < end)

                # mfc_features["Window length (hours)"][mfc].append(window_length_hours)

            elif i < len(cod_events_idx) - 1:
                end = cod_events_idx[i+1]
                mask = (data.index >= start) & (data.index < end)
                # mfc_features["Window length (hours)"][mfc].append(0)
            
            # Last segment of data 
            else:
                mask = (data.index >= start) 
                # mfc_features["Window length (hours)"][mfc].append(0)

            # Select window of data
            window = data.loc[mask]
            # print('Window length', len(window))

            # Get the window of voltage and power data
            V_window = window['Voltage mV']
            P_window = window['Power W']

            # # Update maximum window size
            # window_size = len(V_window)
            # # print(window_size)
            # if window_size > window_size_max:
            #     window_size_max = window_size

            # time_difference = end - start
            # print(time_difference)

            # If there is data in the window
            if V_window.notna().any():

                # -------- Max voltage value --------
                peak_idx = V_window.idxmax()
                V_peak = V_window.loc[peak_idx]
                # print("peak", peak_idx)
                # print("peak voltage mV", V_peak)
                
                # -------- Power at the max voltage value (i.e. max power becuase R is constant) --------        
                P_peak = P_window.loc[peak_idx]

                # -------- COD event labels --------
                # Get the integer index the peak in the window
                peak_position = V_window.index.get_loc(peak_idx)

                # Use this to create an array of 1s up to the peak and 0s after
                COD_event_labels = np.zeros(len(V_window), dtype=np.float32)
                COD_event_labels[:peak_position + 1] = 1

                label_series = pd.Series(COD_event_labels,
                                         index=V_window.index
)
                # -------- Final voltage value --------
                V_final = V_window.iloc[-1]
                # print(V_final)

                # -------- Final power value --------
                P_final = P_window.iloc[-1]
                # print(P_final)

                # -------- Rise time (time from COD event to voltage peak) --------
                rise_time = (peak_idx - start).total_seconds() / (60 * 60 * 24)  

                # -------- Decay slope --------
                # Define end of window
                window_end = window.index[-1]

                # Get closest index 1 day after peak
                # one_day_after_peak = peak_idx + pd.Timedelta(days=1)
                one_hour_after_peak = peak_idx + pd.Timedelta(hours=1)
                one_hour_after_peak = window.index.asof(one_hour_after_peak)

                # Take whichever comes first as end of slope period
                t_end = min(one_hour_after_peak, window_end)
                # print(t_end)

                # Compute time difference in seconds
                dt = (t_end - peak_idx).total_seconds()
                # print(dt)

                # Compute the slope of voltage decay w.r.t time 
                # decay_slope = (V_window.loc[t_end] - V_peak) / dt
                # print(V_window.loc[t_end])
                # print(decay_slope)
                # print()

            else:
                peak_idx = None
                V_peak = None
                P_peak = None
                V_final = None
                P_final = None
                rise_time = np.nan
                # decay_slope = np.nan

            # print(V_window.tolist()[:10])
            # print(COD_event_labels.tolist()[:10])
            # print(V_window.index.copy().tolist()[:10])
            print()

            # Store features for this data window
            voltage_peaks_idx.append(peak_idx)
            mfc_features["Window length (hours)"][mfc].append(window_length_hours)
            mfc_features["Vwindow mV"][mfc].append(V_window.tolist())
            mfc_features["Pwindow W"][mfc].append(P_window.tolist())
            mfc_features["Vpeak mV"][mfc].append(V_peak)
            mfc_features["Ppeak W"][mfc].append(P_peak)
            mfc_features["Vfinal mV"][mfc].append(V_final)
            mfc_features["Pfinal W"][mfc].append(P_final)
            mfc_features["Rise time (days)"][mfc].append(round(rise_time, 6))
            mfc_features["Timewindow"][mfc].append(V_window.index.copy().tolist())
            mfc_features["COD_event_window"][mfc].append(COD_event_labels.tolist())
            # mfc_features["Decay slope (V per s)"][mfc].append(round(decay_slope, 6))

            # -------- Energy generated per COD event ---------
            # Time axis of the window is every value minus the start value, expressed in seconds
            t = (window.index - window.index[0]).total_seconds()

            # Get the series of power values in the window
            power = window['Power W'].values

            # Replace any nan power values with 0
            power = np.nan_to_num(power, nan=0.0)

            # Compute the total energy as the time integral of power
            energy = np.trapezoid(power, t)

            mfc_features["Energy J"][mfc].append(round(energy, 3))

            # plt.figure()
            # plt.plot(V_window.index, V_window, label="Voltage")
            # plt.plot(V_window.index, COD_event_labels, label="COD label")
            # plt.title(f"{mfc}, COD={j}")
            # plt.xlabel("Time")
            # plt.legend()
            # plt.show()

        # -----------------------------------------------
        # -------- Plot voltage peaks ---------
        # -----------------------------------------------

        # Plot voltage data, showing peaks
        # plot_data(data, 
        #           ["Voltage mV"], 
        #           title=mfc, 
        #           voltage_peaks=voltage_peaks_idx,
        #           show_days=False,
        #           show_plot=False
        #           )
        
        # plot_data(data, 
        #           ["Power W"], 
        #           title=mfc, 
        #           voltage_peaks=voltage_peaks_idx,
        #           show_days=False,
        #           show_plot=False
        #           )
        
    # print('Window size max', window_size_max)

    # Pad all time series windows with zero to equal length of largest window 
    # for time_series_feature in ['Vwindow mV', 'Pwindow W']:
    #     for mfc, data in mfc_features[time_series_feature].items():
    #         for i, sample in enumerate(data):
    #             current_length = len(sample)
    #             # print(current_length)
    #             if current_length < window_size_max:
    #                 padding = [0] * (window_size_max - current_length)
    #                 data[i] = sample + padding

    # Verify padding worked
    # for mfc, data in mfc_features['Vwindow mV'].items():
    #     for i, sample in enumerate(data):
    #         current_length = len(sample)
    #         print(current_length)
    # for mfc, data in mfc_features['Pwindow W'].items():
    #     for i, sample in enumerate(data):
    #         current_length = len(sample)
    #         print(current_length)
    

    # Save nested dictionary of {features : {mfc names : mfc data}} to pickle file
    with open(f"../model_data/{output_file_name}.pkl", 'wb') as f:
        pickle.dump(mfc_features, f)

    # # ---------------------------------------------------------------
    # # -------- Save COD event features to excel file ---------
    # # ---------------------------------------------------------------

    # Get string representation of dates of COD events
    cod_events_str = [d.strftime('%d/%m/%Y') for d in cod_events_idx.date]

    # Convert each feature to datastrcuture in order to save to excel file for human readbility   
    with pd.ExcelWriter(f"../output_data/{output_file_name}.xlsx") as writer:
    # with pd.ExcelWriter("/tmp/mfc_features.xlsx") as writer:

        for sheet in mfc_features:

            # Skip saving time series features to excel
            if isinstance(mfc_features[sheet][mfc][0], 
                          (list, tuple, dict, set, np.ndarray, pd.Series, pd.DataFrame)):
                # print(f"skipping {sheet}")
                continue

            # Convert each feature to dataframe with all mfc columns
            df = pd.DataFrame({k: pd.Series(v) for k, v in mfc_features[sheet].items()})
            
            # Set your custom datetime index
            # df.index = cod_events_idx
            df.index = cod_events_str

            # Name it so Excel column is labeled nicely
            df.index.name = "Date"

            # Write to excel file
            # mfc_features[sheet].to_excel(writer, sheet_name=sheet, index=False)
            df.to_excel(writer, sheet_name=sheet)

if __name__ == "__main__":
    extract_and_store_features(input_file_path="../model_data/all_data.pkl",
                               output_file_name="mfc_features",
                               )


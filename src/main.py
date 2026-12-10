from read_excel_data import *
from extract_features import *
# from basic_statistical_analysis import *
from model_performance_comparison import *
# from matplotlib import pyplot as plt
from openpyxl import Workbook
from sklearn.linear_model import Ridge
# from xgboost import XGBRegressor

def select_best_results(results, performance_metric):
    """
    Store the best performing MFC configurations at each window size tested 
    """
    top_configurations = set()

    # Get all widnow sizes tested
    for window_size in set(
        window
        for values in results.values()
        for window in values["window"]
    ):

        # Get R2 values for this window size
        window_results = []

        for series_name, values in results.items():

            if window_size in values["window"]:
                index = values["window"].index(window_size)
                result = values["result"][index]

                window_results.append((series_name, result))

        # Sort by R2 and take the best config
        reverse = True if performance_metric == "R²" else False

        n_configs = 1
        top_configs = sorted(
            window_results,
            key=lambda x: x[1],
            reverse=reverse
        )[:n_configs]

        # Add these configurations to the set
        top_configurations.update(
            series_name for series_name, result in top_configs
        )

    # Filter results excluding those that are not in the set of top configurations
    results = {
        series_name: values
        for series_name, values in results.items()
        if series_name in top_configurations
    }

    return results

def sort_data_by_subset(excel_file, model_name, performance_metric):

    # Read all sheets
    all_sheets = pd.read_excel(excel_file, sheet_name=None)

    # Store time series results for each subset
    results = {}

    # print(all_sheets)

    for sheet_name, df in all_sheets.items():

        # Only use sheets belonging to this model
        if not sheet_name.startswith(f"{model_name}"):
            continue

        # Extract window size from sheet name
        # e.g. "Ridge, Window=0.333"
        window_size = float(
            sheet_name.split("Window=")[1]
        )

        # Process each row
        for _, row in df.iterrows():

            mfc_type = row["MFC Types"]
            resistance = row["Resistances (kOhm)"]
            year = row["Years"]
            n_samples = row["N Samples"]
            # r2 = row["R²"]
            result = row[performance_metric]

            # Name of this data series
            series_name = (
                f"{mfc_type}, "
                f"R={resistance}, "
                f"{year}, "
                f"({n_samples}) "
            )

            # print(series_name)

            # Add new data series to overall results
            if series_name not in results:
                results[series_name] = {
                    "window": [],
                    # "r2": []
                    "result": []
                }

            # Store result from this sheet to data series
            results[series_name]["window"].append(window_size)
            results[series_name]["result"].append(result)

    return results

def plot_data(model, 
              excel_file="../output_data/model_performance.xlsx",
              performance_metric="R²",
              show_best_results_only=True):

    model_name = model.__name__

    excel_file = excel_file

    results = sort_data_by_subset(excel_file, model_name, performance_metric)

    if show_best_results_only:
        results = select_best_results(results, performance_metric)
    
    # Plot
    plt.figure(figsize=(15, 6))

    # colours = plt.cm.tab10(np.linspace(0, 1, len(results)))
    colours = np.vstack([
    plt.cm.tab20(np.linspace(0, 1, 20)),
    plt.cm.tab10(np.linspace(0, 1, 5))
    ])

    for (series_name, values), colour in zip(results.items(), colours):

        # Sort by window size so lines are drawn in the correct order
        sorted_values = sorted(
            zip(values["window"], values["result"])
        )

        windows, result_values = zip(*sorted_values)

        plt.plot(
            windows,
            result_values,
            marker="o",
            label=series_name,
            color=colour
        )

    if performance_metric == "R²":
        plt.ylim(-1, 1)
    else:
        plt.ylim(0, 1000)

    plt.xlabel("Window size (hours)")
    plt.ylabel(performance_metric)
    plot_title = f"{performance_metric} vs Window Size — {model_name}"
    if show_best_results_only:
        plot_title += " - best"
    plt.title(plot_title)

    plt.legend(
        # title="Configuration",
        bbox_to_anchor=(1.05, 1),
        loc="upper left"
    )

    plt.grid(True)
    plt.tight_layout()
    plt.subplots_adjust(right=0.7)
    plt.savefig(f"../output_data/figs/{plot_title}.png")
    # plt.show()
    plt.close()
    

# Create a new workbook
wb = Workbook()
# Remove the default empty sheet
wb.remove(wb.active)

# Setup models to investigate
models = [Ridge, XGBRegressor]
# models = [Ridge]#, XGBRegressor]
model_params = [ridge_params, xgb_params]
scale_features= [True, False]

# Set of features from MFC data to use in COD prediction 
feature_set = [
                    'Vpeak mV', 
                    # 'Ppeak W', 
                    # 'Energy J', 
                    # 'Resistance kOhms', 
                    # 'Vfinal mV', 
                    # 'Pfinal W'
                    ]

# Period (hours) of data following a COD event to use for COD prediction 
window_lengths = [1/12, 1/6, 1/3, 1/2, 1, 2, 3]#, 4, 5, 6]
# window_lengths = [1/12, 1/6, 1/3, 1/2, 1, 2, 3, 4, 5, 12, 18]


def main():

    """
    Imports raw data from excel file
    Formats data for the model
    Stores the formatted data as a pickle file for later use
    Therefore, after first use, this line can be commented out 
    """
    # import_data("../Biosensor data from the start (13-06-24) until 06-01-25.xlsx")

    # Test model prediction of COD at different window lengths 
    for i, window_length in enumerate(window_lengths):

        # Extract features for windows of the specified length 
        extract_and_store_features(input_file_path="../model_data/all_data.pkl",
                                   output_file_name="mfc_features",
                                   window_length_hours=window_length
                                  )

        # Run basic statistical analysis on features in excel file and plot data
        # analyse_basic_statistics(file_path=feature_data_file_path)

        # Test prediction of COD using ML model(s), at the current post-COD event data window size 
        compare_input_data_configurations(
                features=feature_set,
                labels=['COD'],
                mfc_types_all = [
                    r"10\*10\s*AC",     # Carbon veil + activated carbon
                    r"20\*30\s*AC",
                    r"10\*10(?!\s*AC)", # Carbon veil
                    r"20\*30(?!\s*AC)"
                    ],
                resistances_all = [0.1, 1, 3],
                # resistances_all = [1],
                years_all = [2024, 2025],
                wb=wb,
                # years_all = [2024],#, 2025],
                # models = [Ridge, XGBRegressor],
                models=models,
                # target_data_points = 25,
                target_data_points=10,
                model_params=model_params,
                # test_combinations=False,
                test_years = 'all_combos',
                downsample=False,
                scale_features=scale_features,
                verbose=False,
                window_length=window_length
        )

    # Plot the data for each moodel tested 
    for model in models:
        for metric in ["R²", "MAE"]:
            plot_data(model, 
                    excel_file="../output_data/model_performance.xlsx",
                    performance_metric=metric,
                    show_best_results_only=True)

if __name__ == "__main__":
    main()

#     # for model in models:
#     #     for metric in ["R²", "MAE"]:
#     #         plot_data(model, 
#     #                 excel_file="model_performance.xlsx",
#     #                 performance_metric=metric,
#     #                 # show_best_results_only=False
#     #                 )
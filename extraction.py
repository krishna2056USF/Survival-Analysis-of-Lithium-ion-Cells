import os
import pandas as pd
# from tqdm import tqdm
import re

ROOT_DIR = "originalDataset"

# Output paths
OUTPUT_DIR = "merged_output"
os.makedirs(OUTPUT_DIR, exist_ok=True)
CSV_PATH = os.path.join(OUTPUT_DIR, "merged_CALCE_continuous_cycling_data.csv")
PARQUET_PATH = os.path.join(OUTPUT_DIR, "merged_CALCE_continuous_cycling_data.parquet")

def parse_filename(filename):
    """
    Parses filenames like 'DOE-001-050-10DU 01.xlsx'
    Returns (cycle_range, temperature, condition_number)
    """
    # Remove prefix and suffix
    base = filename.replace("DOE-", "").replace(".xlsx", "")
    
    # Match using regex
    match = re.match(r"(\d{3}-\d{3})-(\d{2}DU)[ -](\d{2})", base)
    if match:
        cycle_range, temperature, condition_number = match.groups()
        return cycle_range, temperature, condition_number
    else:
        return None, None, None



# Master list to collect all data
all_data = []

# Walk through each folder inside the root dataset
for cycle_folder in sorted(os.listdir(ROOT_DIR)):
    cycle_folder_path = os.path.join(ROOT_DIR, cycle_folder)

    if not os.path.isdir(cycle_folder_path):
        print(f"Skipping {cycle_folder_path} as it is not a directory.")
        continue

    # for file in tqdm(os.listdir(cycle_folder_path), desc=f"Processing {cycle_folder}"):
    for file in sorted(os.listdir(cycle_folder_path)):
        
        print(f"\nProcessing file: {file}")
        if not file.endswith(".xlsx"):
            print(f"Skipping {file} as it is not an Excel file.")
            continue

        file_path = os.path.join(cycle_folder_path, file)

        try:
            cycle_range, temperature_str, condition_number = parse_filename(file)
            print(f"Parsed filename: {cycle_range}, {temperature_str}, {condition_number}")
            temperature = int(temperature_str.replace("DU", ""))

            raw_info = pd.read_excel(file_path, sheet_name="Global_Info", header=None, engine="openpyxl")
            header_row_idx = raw_info[
                raw_info.apply(lambda row: row.astype(str).str.lower().str.strip().str.contains("sample no").any(), axis=1)
            ].index[0]

            global_info = raw_info.iloc[header_row_idx + 1:].copy()
            global_info.columns = raw_info.iloc[header_row_idx].astype(str).str.strip().str.lower()
            global_info = global_info[["sample no", "channel"]].dropna(subset=["sample no", "channel"]).reset_index(drop=True)

            # Process each row (sample) in Global Info
            for _, row in global_info.iterrows():
                sample_no = str(row["sample no"]).strip()  # e.g., "01-003"
                channel = int(row["channel"])
                sample_condition, sample_number = sample_no.split("-")

                channel_sheet_name = f"Channel_{channel}_1"

                try:
                    sample_data = pd.read_excel(file_path, sheet_name=channel_sheet_name, engine="openpyxl")

                    if sample_data.empty:
                        print(f"Skipping {file_path} - {channel_sheet_name} as it is empty.")   
                        continue

                    # Standardize datetime
                    print(f"Processing {file_path} - {channel_sheet_name}")
                    if "Date_Time" in sample_data.columns:
                        sample_data["Date_Time"] = pd.to_datetime(sample_data["Date_Time"], errors='coerce')

                    # Add metadata columns
                    sample_data["Condition Number"] = int(sample_condition)
                    sample_data["Sample Number"] = int(sample_number)
                    sample_data["Channel"] = channel
                    sample_data["Cycle Range"] = cycle_range
                    sample_data["Temperature (°C)"] = temperature
                    sample_data["Source File"] = file

                    all_data.append(sample_data)

                except Exception as e:
                    print(f"Error reading {file_path} - {channel_sheet_name}: {e}")
                    # Could not read Channel sheet
                    continue

        except Exception as e:
            print(f"Error processing {file_path}: {e}")
            # Could not read Global Info or metadata
            continue

merged_df = pd.concat(all_data, ignore_index=True)

merged_df.to_csv(CSV_PATH, index=False)
# merged_df.to_parquet(PARQUET_PATH, index=False)

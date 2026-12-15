
import requests
import csv
import json
from pathlib import Path
from datetime import datetime
import os

# ============================================================
# 1. CONFIGURATION
# ============================================================

DATASET_CODE = "nrg_cb_eim"

API_URL = (
    "https://ec.europa.eu/eurostat/api/"
    "dissemination/statistics/1.0/data/"
    + DATASET_CODE
)

START_DATE = "2020-01"

EU27_COUNTRIES = {
    "BE": "Belgium",
    "BG": "Bulgaria",
    "CZ": "Czechia",
    "DK": "Denmark",
    "DE": "Germany",
    "EE": "Estonia",
    "IE": "Ireland",
    "EL": "Greece",
    "ES": "Spain",
    "FR": "France",
    "HR": "Croatia",
    "IT": "Italy",
    "CY": "Cyprus",
    "LV": "Latvia",
    "LT": "Lithuania",
    "LU": "Luxembourg",
    "HU": "Hungary",
    "MT": "Malta",
    "NL": "Netherlands",
    "AT": "Austria",
    "PL": "Poland",
    "PT": "Portugal",
    "RO": "Romania",
    "SI": "Slovenia",
    "SK": "Slovakia",
    "FI": "Finland",
    "SE": "Sweden"
}

# ============================================================
# OUTPUT DIRECTORY
# ============================================================

# Windows:
# OUTPUT_DIR = Path(r"C:\Users\kuche\Downloads")

# Ubuntu:
# OUTPUT_DIR = Path.home() / "Downloads"

# Google Colab:
# OUTPUT_DIR = Path("/content")

# Automatically detect Google Colab
try:
    import google.colab
    IN_COLAB = True
except ImportError:
    IN_COLAB = False

if IN_COLAB:
    OUTPUT_DIR = Path("/content")
else:
    OUTPUT_DIR = Path.cwd()

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

CSV_FILE = OUTPUT_DIR / "EU27_Monthly_Electricity_Consumption.csv"
JSON_FILE = OUTPUT_DIR / "EU27_Monthly_Electricity_Consumption.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 EnergyDataResearch/1.0"
}

# ============================================================
# 2. FETCH EUROSTAT DATA
# ============================================================

def fetch_eurostat_data():

    print("\nConnecting to Eurostat API...")

    params = [
        ("format", "JSON"),
        ("lang", "EN"),
        ("freq", "M"),
        ("unit", "GWH"),
        ("sinceTimePeriod", START_DATE)
    ]

    for country_code in EU27_COUNTRIES:
        params.append(("geo", country_code))

    response = requests.get(
        API_URL,
        params=params,
        headers=HEADERS,
        timeout=120
    )

    print("HTTP Status:", response.status_code)

    response.raise_for_status()

    data = response.json()

    if "error" in data:
        raise RuntimeError(str(data["error"]))

    print("Eurostat data downloaded successfully!")

    return data


# ============================================================
# 3. DIMENSION PROCESSING
# ============================================================

def get_dimension_positions(dimension):

    index = dimension["category"]["index"]

    if isinstance(index, dict):
        return {
            code: int(position)
            for code, position in index.items()
        }

    if isinstance(index, list):
        return {
            code: position
            for position, code in enumerate(index)
        }

    raise ValueError("Unsupported dimension index.")


def get_block_value(block, position):

    if isinstance(block, list):
        if position < len(block):
            return block[position]
        return None

    if isinstance(block, dict):
        return block.get(str(position))

    return None


def calculate_flat_position(
    dimension_ids,
    dimension_sizes,
    positions,
    geo_code,
    time_code
):

    flat_position = 0

    for i, dimension_id in enumerate(dimension_ids):

        dimension_name = dimension_id.lower()

        if dimension_name == "geo":
            code = geo_code

        elif dimension_name == "time":
            code = time_code

        else:

            available_codes = list(positions[dimension_id])

            if len(available_codes) != 1:
                raise ValueError(
                    f"Unexpected dimension: {dimension_id}"
                )

            code = available_codes[0]

        if code not in positions[dimension_id]:
            return None

        dimension_position = positions[dimension_id][code]

        flat_position = (
            flat_position * dimension_sizes[i]
            + dimension_position
        )

    return flat_position


# ============================================================
# 4. DECODE DATA
# ============================================================

def decode_eurostat_data(data):

    print("\nProcessing Eurostat data...")

    dimension_ids = data["id"]
    dimension_sizes = data["size"]
    dimensions = data["dimension"]

    positions = {}

    for dimension_id in dimension_ids:
        positions[dimension_id] = get_dimension_positions(
            dimensions[dimension_id]
        )

    dimension_lookup = {
        dimension_id.lower(): dimension_id
        for dimension_id in dimension_ids
    }

    geo_dimension = dimension_lookup["geo"]
    time_dimension = dimension_lookup["time"]

    time_periods = sorted(
        positions[time_dimension],
        key=lambda code: positions[time_dimension][code]
    )

    time_periods = [
        period for period in time_periods
        if period >= START_DATE
    ]

    if not time_periods:
        raise ValueError("No monthly dates found.")

    values = data.get("value", {})

    rows = []

    for country_code, country_name in EU27_COUNTRIES.items():

        for period in time_periods:

            flat_position = calculate_flat_position(
                dimension_ids,
                dimension_sizes,
                positions,
                country_code,
                period
            )

            raw_value = (
                get_block_value(values, flat_position)
                if flat_position is not None
                else None
            )

            if raw_value is None or raw_value == ":":
                consumption = None
            else:
                consumption = float(raw_value)

            date_object = datetime.strptime(
                period,
                "%Y-%m"
            )

            rows.append({

                "Country": country_name,

                "Country_Code": country_code,

                "Date": period,

                "Year": date_object.year,

                "Month": date_object.strftime("%B"),

                "Electricity_Available_for_Final_Consumption_GWh":
                    consumption,

                "Unit": "GWh"

            })

    return rows, time_periods


# ============================================================
# 5. SAVE CSV
# ============================================================

def save_csv(rows):

    with open(
        CSV_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=rows[0].keys()
        )

        writer.writeheader()
        writer.writerows(rows)

    print("\nCSV saved:", CSV_FILE)


# ============================================================
# 6. SAVE JSON
# ============================================================

def save_json(rows):

    with open(
        JSON_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            rows,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nJSON saved:", JSON_FILE)


# ============================================================
# 7. AUTOMATIC DOWNLOAD
# ============================================================

def download_files():

    print("\nPreparing file downloads...")

    if IN_COLAB:

        from google.colab import files

        files.download(str(CSV_FILE))
        files.download(str(JSON_FILE))

        print("\nBoth files sent for download!")

    else:

        print("\nFiles are available in:")
        print(OUTPUT_DIR)

        print("\nCSV:", CSV_FILE)
        print("JSON:", JSON_FILE)

        # Open Downloads folder on Windows
        if os.name == "nt" and OUTPUT_DIR.name == "Downloads":
            os.startfile(str(OUTPUT_DIR))


# ============================================================
# 8. SUMMARY
# ============================================================

def display_summary(rows, periods):

    available = sum(
        1 for row in rows
        if row["Electricity_Available_for_Final_Consumption_GWh"]
        is not None
    )

    missing = len(rows) - available

    print("\n" + "=" * 65)
    print("EU27 ELECTRICITY CONSUMPTION REPORT")
    print("=" * 65)

    print("Dataset:", DATASET_CODE)
    print("Countries:", len(EU27_COUNTRIES))
    print("Date range:", periods[0], "to", periods[-1])
    print("Total months:", len(periods))
    print("Total records:", len(rows))
    print("Available observations:", available)
    print("Missing observations:", missing)

    print("=" * 65)

    print("\nFirst 10 records:")

    for row in rows[:10]:
        print(row)

    print("\nSCRAPING COMPLETED SUCCESSFULLY!")


# ============================================================
# 9. MAIN
# ============================================================

def main():

    try:

        data = fetch_eurostat_data()

        rows, periods = decode_eurostat_data(data)

        if not rows:
            raise ValueError("No records generated.")

        save_csv(rows)

        save_json(rows)

        display_summary(rows, periods)

        download_files()

    except requests.exceptions.RequestException as error:

        print("\nAPI REQUEST FAILED:", error)

    except (ValueError, KeyError, TypeError) as error:

        print("\nDATA PROCESSING FAILED:", error)

    except RuntimeError as error:

        print("\nEUROSTAT ERROR:", error)


if __name__ == "__main__":
    main()

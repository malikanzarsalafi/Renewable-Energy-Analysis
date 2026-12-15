
import os
import requests
import csv
import json

from bs4 import BeautifulSoup
from datetime import datetime
from pathlib import Path

# ============================================================
# 1. CONFIGURATION
# ============================================================

DATASET_CODE = "nrg_cb_pem"

BROWSER_URL = (
    "https://ec.europa.eu/eurostat/databrowser/"
    "view/nrg_cb_pem/default/table?lang=en"
)

API_URL = (
    "https://ec.europa.eu/eurostat/api/"
    "dissemination/statistics/1.0/data/"
    + DATASET_CODE
)

START_DATE = "2020-01"
DATE_FORMAT = "%d-%m-%Y"

# Exactly 27 EU countries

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
# 2. AUTOMATIC OUTPUT PATH CONFIGURATION
# ============================================================

# Detect Google Colab

try:
    from google.colab import files as colab_files
    IS_COLAB = True

except ImportError:
    IS_COLAB = False
    colab_files = None


# Detect Windows / WSL / Ubuntu

WINDOWS_DOWNLOADS = Path(
    r"C:\Users\kuche\Downloads"
)

WSL_DOWNLOADS = Path(
    "/mnt/c/Users/kuche/Downloads"
)

if IS_COLAB:

    # Google Colab cannot directly access your Windows C drive
    OUTPUT_DIR = Path("/content/output")

elif os.name == "nt":

    # Python running directly on Windows
    OUTPUT_DIR = WINDOWS_DOWNLOADS

elif WSL_DOWNLOADS.parent.exists():

    # Ubuntu running through WSL
    OUTPUT_DIR = WSL_DOWNLOADS

else:

    # Regular Ubuntu or another Linux environment
    OUTPUT_DIR = Path.cwd() / "EU27_Electricity_Output"


# Automatically create output folder

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)


# Output filenames

CSV_FILE = (
    OUTPUT_DIR /
    "EU27_Total_Electricity_Generation_2020_Latest.csv"
)

JSON_FILE = (
    OUTPUT_DIR /
    "EU27_Total_Electricity_Generation_2020_Latest.json"
)


# Request headers

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
}


# ============================================================
# 3. SCRAPE WEBSITE HTML USING BEAUTIFULSOUP
# ============================================================

def scrape_website_html(session):

    print("\nConnecting to Eurostat website...")

    response = session.get(
        BROWSER_URL,
        headers=HEADERS,
        timeout=60
    )

    print(
        "Website HTTP Status:",
        response.status_code
    )

    response.raise_for_status()

    soup = BeautifulSoup(
        response.text,
        "html.parser"
    )

    # Extract website title

    if soup.title:

        website_title = soup.title.get_text(
            " ",
            strip=True
        )

    else:

        website_title = "Eurostat Data Browser"

    # Extract meta description

    description_tag = soup.find(
        "meta",
        attrs={"name": "description"}
    )

    description = ""

    if description_tag:

        description = description_tag.get(
            "content",
            ""
        )

    # Find HTML tables

    html_tables = soup.find_all("table")

    print("Website Title:", website_title)

    print(
        "HTML Tables Found:",
        len(html_tables)
    )

    if description:

        print("Description:", description)

    if not html_tables:

        print(
            "Numerical table is dynamically loaded. "
            "Continuing with official Eurostat data download."
        )

    print(
        "BeautifulSoup website inspection completed!"
    )

    return soup


# ============================================================
# 4. DOWNLOAD TOTAL ELECTRICITY GENERATION DATA
# ============================================================

def fetch_eurostat_data(session):

    print(
        "\nDownloading TOTAL electricity generation data..."
    )

    params = [
        ("format", "JSON"),
        ("lang", "en"),
        ("freq", "M"),
        ("siec", "TOTAL"),
        ("unit", "GWH"),
        ("sinceTimePeriod", START_DATE)
    ]

    # Select exactly 27 EU countries

    for country_code in EU27_COUNTRIES:

        params.append(
            ("geo", country_code)
        )

    response = session.get(
        API_URL,
        params=params,
        headers=HEADERS,
        timeout=180
    )

    print(
        "Data Request HTTP Status:",
        response.status_code
    )

    response.raise_for_status()

    data = response.json()

    if "error" in data:

        raise RuntimeError(
            "Eurostat API Error: " + str(data["error"])
        )

    print(
        "TOTAL electricity generation data downloaded!"
    )

    return data


# ============================================================
# 5. READ JSON-STAT DIMENSIONS
# ============================================================

def get_index_map(dimension):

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

    raise ValueError(
        "Unknown dimension index format."
    )


def get_codes(index_map):

    return sorted(
        index_map.keys(),
        key=lambda code: index_map[code]
    )


# ============================================================
# 6. READ OBSERVATION VALUE
# ============================================================

def read_value(values, position):

    if isinstance(values, dict):

        return values.get(str(position))

    if isinstance(values, list):

        if position < len(values):

            return values[position]

    return None


# ============================================================
# 7. CONVERT VALUE TO NUMBER
# ============================================================

def convert_value(value):

    if value in (None, "", ":"):

        return None

    try:

        return float(value)

    except (ValueError, TypeError):

        return None


# ============================================================
# 8. CALCULATE JSON-STAT POSITION
# ============================================================

def calculate_position(
    dimension_ids,
    dimension_sizes,
    index_maps,
    coordinates
):

    position = 0

    for i, dimension_id in enumerate(dimension_ids):

        code = coordinates[dimension_id]

        dimension_map = index_maps[dimension_id]

        if code not in dimension_map:

            return None

        dimension_position = (
            dimension_map[code]
        )

        position = (
            position * dimension_sizes[i]
            + dimension_position
        )

    return position


# ============================================================
# 9. DECODE EUROSTAT DATA
# ============================================================

def decode_data(data):

    print(
        "\nProcessing total electricity generation..."
    )

    dimension_ids = data["id"]

    dimension_sizes = data["size"]

    dimensions = data["dimension"]

    # Build dimension lookup

    dimension_lookup = {
        dimension_id.lower(): dimension_id
        for dimension_id in dimension_ids
    }

    required_dimensions = [
        "geo",
        "time",
        "siec"
    ]

    for required in required_dimensions:

        if required not in dimension_lookup:

            raise ValueError(
                f"Missing required dimension: {required}"
            )

    geo_dim = dimension_lookup["geo"]

    time_dim = dimension_lookup["time"]

    siec_dim = dimension_lookup["siec"]

    # Create index maps

    index_maps = {}

    for dimension_id in dimension_ids:

        index_maps[dimension_id] = (
            get_index_map(
                dimensions[dimension_id]
            )
        )

    # Verify TOTAL selection

    siec_codes = get_codes(
        index_maps[siec_dim]
    )

    if siec_codes != ["TOTAL"]:

        raise ValueError(
            f"Expected only TOTAL, but received: {siec_codes}"
        )

    # Extract monthly periods

    time_periods = get_codes(
        index_maps[time_dim]
    )

    time_periods = [
        period
        for period in time_periods
        if (
            len(period) == 7
            and period[4] == "-"
            and period >= START_DATE
        )
    ]

    if not time_periods:

        raise ValueError(
            "No monthly observations returned."
        )

    # Check available countries

    available_geo = set(
        index_maps[geo_dim]
    )

    countries_missing = [
        code
        for code in EU27_COUNTRIES
        if code not in available_geo
    ]

    # Additional dimensions such as FREQ and UNIT
    # should contain only one selected value.

    fixed_dimensions = {}

    for dimension_id in dimension_ids:

        dimension_name = dimension_id.lower()

        if dimension_name in [
            "geo",
            "time",
            "siec"
        ]:

            continue

        codes = get_codes(
            index_maps[dimension_id]
        )

        if len(codes) != 1:

            raise ValueError(
                f"Unexpected values in {dimension_id}: {codes}"
            )

        fixed_dimensions[dimension_id] = codes[0]

    values = data.get("value", {})

    statuses = data.get("status", {})

    rows = []

    # ========================================================
    # COUNTRY x MONTH
    # TOTAL ONLY
    # ========================================================

    for country_code, country_name in EU27_COUNTRIES.items():

        for period in time_periods:

            coordinates = {}

            coordinates[geo_dim] = country_code

            coordinates[time_dim] = period

            coordinates[siec_dim] = "TOTAL"

            coordinates.update(
                fixed_dimensions
            )

            position = calculate_position(
                dimension_ids,
                dimension_sizes,
                index_maps,
                coordinates
            )

            if position is None:

                raw_value = None

                raw_status = None

            else:

                raw_value = read_value(
                    values,
                    position
                )

                raw_status = read_value(
                    statuses,
                    position
                )

            # Convert numerical value

            generation = convert_value(
                raw_value
            )

            # Date format: DD-MM-YYYY

            date_object = datetime.strptime(
                period,
                "%Y-%m"
            )

            formatted_date = date_object.strftime(
                DATE_FORMAT
            )

            # Observation flag

            flag = (
                str(raw_status)
                if raw_status is not None
                else ""
            )

            if generation is None and not flag:

                flag = "MISSING"

            # Final output contains exactly 7 columns

            rows.append({

                "Country": country_name,

                "Date": formatted_date,

                "Year": date_object.year,

                "Month": date_object.strftime("%B"),

                "Total_Net_Electricity_Generation_GWh":
                    generation,

                "Unit": "GWh",

                "Observation_Flag": flag

            })

    # Sort by country and chronological date

    rows.sort(
        key=lambda row: (
            row["Country"],
            datetime.strptime(
                row["Date"],
                DATE_FORMAT
            )
        )
    )

    return (
        rows,
        time_periods,
        countries_missing
    )


# ============================================================
# 10. SAVE CSV
# ============================================================

def save_csv(rows):

    if not rows:

        raise ValueError(
            "No records available."
        )

    with open(
        CSV_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0].keys())
        )

        writer.writeheader()

        writer.writerows(rows)

    print("\nCSV successfully saved:")

    print(CSV_FILE.resolve())


# ============================================================
# 11. SAVE JSON
# ============================================================

def save_json(rows):

    if not rows:

        raise ValueError(
            "No records available."
        )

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

    print("\nJSON successfully saved:")

    print(JSON_FILE.resolve())


# ============================================================
# 12. DISPLAY SCRAPING SUMMARY
# ============================================================

def display_summary(
    rows,
    periods,
    countries_missing
):

    available = sum(
        1
        for row in rows
        if row[
            "Total_Net_Electricity_Generation_GWh"
        ] is not None
    )

    missing = len(rows) - available

    print("\n" + "=" * 70)

    print("EU27 TOTAL ELECTRICITY GENERATION")

    print("SCRAPING COMPLETED")

    print("=" * 70)

    print("Dataset:", DATASET_CODE)

    print("Countries requested:", len(EU27_COUNTRIES))

    print("SIEC selection: TOTAL")

    print("Frequency: Monthly")

    print("Unit: GWh")

    print("Total months:", len(periods))

    print(
        "Date range:",
        periods[0],
        "to",
        periods[-1]
    )

    print("Total rows:", len(rows))

    print("Available observations:", available)

    print("Missing observations:", missing)

    print(
        "Countries absent from API response:",
        len(countries_missing)
    )

    print("Date format: DD-MM-YYYY")

    print("=" * 70)

    # Country-wise summary

    print("\nCOUNTRY-WISE SUMMARY")

    for country_name in EU27_COUNTRIES.values():

        country_rows = [
            row
            for row in rows
            if row["Country"] == country_name
        ]

        available_count = sum(
            1
            for row in country_rows
            if row[
                "Total_Net_Electricity_Generation_GWh"
            ] is not None
        )

        print(
            f"{country_name:18} | "
            f"{available_count:3}/{len(country_rows):3} "
            "available months"
        )

    # Display first five records

    print("\nFIRST 5 RECORDS")

    for row in rows[:5]:

        print(row)

    print("\nOUTPUT FILES CREATED")

    print(CSV_FILE.name)

    print(JSON_FILE.name)

    print("\nOUTPUT DIRECTORY:")

    print(OUTPUT_DIR.resolve())

    print("\nSCRAPING FINISHED SUCCESSFULLY!")


# ============================================================
# 13. DOWNLOAD FILES TO YOUR COMPUTER
# ============================================================

def deliver_files():

    if IS_COLAB:

        print(
            "\nDownloading files to your computer..."
        )

        colab_files.download(str(CSV_FILE))

        colab_files.download(str(JSON_FILE))

        print(
            "Downloads initiated. Check your browser Downloads folder."
        )

    elif os.name == "nt":

        print(
            "\nFiles saved directly to Windows Downloads:"
        )

        print(OUTPUT_DIR)

    elif str(OUTPUT_DIR).startswith("/mnt/c/"):

        print(
            "\nFiles saved directly to your Windows Downloads folder:"
        )

        print(OUTPUT_DIR)

    else:

        print(
            "\nYour Python environment is running on Linux."
        )

        print(
            "To download the files to your computer, use these notebook links:"
        )

        try:

            from IPython.display import display, FileLink

            display(FileLink(str(CSV_FILE)))

            display(FileLink(str(JSON_FILE)))

        except ImportError:

            print("CSV:", CSV_FILE.resolve())

            print("JSON:", JSON_FILE.resolve())


# ============================================================
# 14. MAIN EXECUTION
# ============================================================

def main():

    session = requests.Session()

    try:

        # Step 1: Inspect website using BeautifulSoup

        scrape_website_html(session)

        # Step 2: Download TOTAL generation data

        data = fetch_eurostat_data(session)

        # Step 3: Process data

        (
            rows,
            periods,
            countries_missing
        ) = decode_data(data)

        # Step 4: Save CSV

        save_csv(rows)

        # Step 5: Save JSON

        save_json(rows)

        # Step 6: Display report

        display_summary(
            rows,
            periods,
            countries_missing
        )

        # Step 7: Deliver files to computer

        deliver_files()

    except requests.exceptions.RequestException as error:

        print("\nNETWORK ERROR:")

        print(error)

    except (
        ValueError,
        KeyError,
        TypeError
    ) as error:

        print("\nDATA PROCESSING ERROR:")

        print(error)

    except RuntimeError as error:

        print("\nEUROSTAT ERROR:")

        print(error)

    finally:

        session.close()


if __name__ == "__main__":

    main()


# ============================================================
# EUROPEAN ELECTRICITY PRICES DATA SCRAPER
# Website: Ember Energy
# Period: 2020-2026
# Output: JSON + CSV
# Environment: Google Colab
# ============================================================

# ============================================================
# 1. IMPORT LIBRARIES
# ============================================================

import requests
import json
import csv
import os
import time

from bs4 import BeautifulSoup
from pathlib import Path
from google.colab import files

# ============================================================
# 2. CONFIGURATION
# ============================================================

PAGE_URL = "https://ember-energy.org/data/european-electricity-prices-and-costs/"

EXPECTED_CHART_ID = "18860033"

START_YEAR = 2020
END_YEAR = 2026

# Google Colab output folder
DOWNLOAD_FOLDER = Path("/content/downloads")

DOWNLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

# Output files
JSON_FILE = DOWNLOAD_FOLDER / "europe_electricity_prices_2020_2026.json"

CSV_FILE = DOWNLOAD_FOLDER / "europe_electricity_prices_2020_2026.csv"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/131.0.0.0 Safari/537.36"
}

# ============================================================
# 3. CREATE REQUEST SESSION
# ============================================================

session = requests.Session()
session.headers.update(HEADERS)

# ============================================================
# 4. CONNECT TO EMBER WEBSITE
# ============================================================

print("=" * 60)
print("CONNECTING TO EMBER ENERGY WEBSITE")
print("=" * 60)

response = session.get(PAGE_URL, timeout=30)

response.raise_for_status()

print("Website connected successfully!")
print("HTTP Status:", response.status_code)

# ============================================================
# 5. PARSE WEBSITE USING BEAUTIFULSOUP
# ============================================================

soup = BeautifulSoup(response.text, "html.parser")

page_title = (
    soup.title.get_text(strip=True)
    if soup.title else "Unknown"
)

print("\nWebsite Title:", page_title)

print("BeautifulSoup HTML parsing completed!")

# ============================================================
# 6. FIND FLOURISH CHART ID
# ============================================================

print("\nSearching for target Flourish chart...")

chart_id = None

for div in soup.find_all("div", class_="flourish-embed"):

    data_src = div.get("data-src", "")

    if data_src.startswith("visualisation/"):

        found_id = data_src.split("/")[1].split("?")[0]

        if found_id == EXPECTED_CHART_ID:

            chart_id = found_id
            break

if not chart_id:

    raise Exception(
        f"Chart ID {EXPECTED_CHART_ID} not found in webpage HTML."
    )

print("Target Flourish chart found!")
print("Chart ID:", chart_id)

# ============================================================
# 7. RETRIEVE FLOURISH CHART DATA
# ============================================================

print("\nDownloading Flourish chart data...")

json_url = (
    f"https://public.flourish.studio/"
    f"visualisation/{chart_id}/visualisation.json"
)

chart_response = session.get(
    json_url,
    timeout=60
)

chart_response.raise_for_status()

chart = chart_response.json()

print("Chart data downloaded successfully!")

# ============================================================
# 8. VERIFY CHART INFORMATION
# ============================================================

chart_title = (
    chart.get("state", {})
         .get("layout", {})
         .get("title", "")
)

print("\nChart Title:", chart_title)

# ============================================================
# 9. EXTRACT NUMERICAL DATASET
# ============================================================

dataset = chart.get("data", {}).get("data")

if not isinstance(dataset, list) or not dataset:

    raise Exception(
        "Chart numerical dataset is missing or unavailable."
    )

column_names = dataset[0]

print("\nOriginal Dataset Columns:")
print(column_names)

if len(column_names) < 7:

    raise Exception(
        "Unexpected dataset structure. At least 7 columns expected."
    )

# ============================================================
# 10. CONVERT NUMERICAL VALUES
# ============================================================

def convert_number(value):

    if value is None or str(value).strip() == "":
        return None

    try:
        return float(value)

    except (ValueError, TypeError):
        return None

# ============================================================
# 11. EXTRACT AND FILTER DATA
# ============================================================

print("\nProcessing electricity price records...")

electricity_data = []

for row in dataset[1:]:

    if not isinstance(row, (list, tuple)) or len(row) < 7:
        continue

    country_label = str(row[0]).strip()

    date = str(row[1]).strip()

    month = str(row[2]).strip()

    electricity_price = row[4]

    carbon_cost = row[5]

    fuel_cost = row[6]

    if not date:
        continue

    try:

        year = int(date[:4])

    except ValueError:

        continue

    # Filter 2020-2026
    if not START_YEAR <= year <= END_YEAR:
        continue

    # Separate country and unit
    if " - " in country_label:

        country, unit = country_label.rsplit(" - ", 1)

    else:

        country = country_label
        unit = ""

    # Validate electricity price
    try:

        electricity_price = float(electricity_price)

    except (ValueError, TypeError):

        continue

    # Store records
    electricity_data.append({

        "country": country,

        "date": date,

        "month": month,

        "year": year,

        "electricity_price": electricity_price,

        "currency": "EUR",

        "unit": unit if unit else "€/MWh",

        "fuel_cost": convert_number(fuel_cost),

        "carbon_cost": convert_number(carbon_cost)

    })

# ============================================================
# 12. SORT DATA
# ============================================================

electricity_data.sort(
    key=lambda x: (x["country"], x["date"])
)

print("\nData processing completed!")

# ============================================================
# 13. EXPORT JSON FILE
# ============================================================

print("\nCreating JSON file...")

with open(
    JSON_FILE,
    "w",
    encoding="utf-8"
) as json_file:

    json.dump(
        electricity_data,
        json_file,
        indent=4,
        ensure_ascii=False
    )

print("JSON file created successfully!")

# ============================================================
# 14. EXPORT CSV FILE
# ============================================================

print("\nCreating CSV file...")

if electricity_data:

    fieldnames = list(electricity_data[0].keys())

    with open(
        CSV_FILE,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames
        )

        writer.writeheader()

        writer.writerows(electricity_data)

    print("CSV file created successfully!")

else:

    print("No matching records found. CSV not created.")

# ============================================================
# 15. DISPLAY SCRAPING SUMMARY
# ============================================================

print("\n" + "=" * 60)

print("SCRAPING COMPLETED SUCCESSFULLY")

print("=" * 60)

print("Website:", PAGE_URL)

print("Chart ID:", chart_id)

print("Chart Title:", chart_title)

print("Requested Period:", START_YEAR, "-", END_YEAR)

print("Total Records:", len(electricity_data))

print(
    "Total Countries:",
    len(set(row["country"] for row in electricity_data))
)

if electricity_data:

    all_dates = [
        row["date"]
        for row in electricity_data
    ]

    print("First Date:", min(all_dates))

    print("Last Date:", max(all_dates))

    print("\nFirst 10 Records:")

    for record in electricity_data[:10]:

        print(record)

else:

    print("\nNo matching records available.")

# ============================================================
# 16. VERIFY EXPORTED FILES
# ============================================================

print("\n" + "=" * 60)

print("EXPORTED FILES")

print("=" * 60)

for file_path in [JSON_FILE, CSV_FILE]:

    if file_path.exists():

        print("\nFile:", file_path.name)

        print(
            "File Size:",
            round(file_path.stat().st_size / 1024, 2),
            "KB"
        )

        print("Location:", file_path)

# ============================================================
# 17. AUTOMATICALLY DOWNLOAD FILES TO YOUR COMPUTER
# ============================================================

print("\n" + "=" * 60)

print("STARTING FILE DOWNLOAD")

print("=" * 60)

if JSON_FILE.exists():

    print("\nDownloading JSON file...")

    files.download(str(JSON_FILE))

    time.sleep(2)

if CSV_FILE.exists():

    print("\nDownloading CSV file...")

    files.download(str(CSV_FILE))

print("\nBoth file download requests have been submitted!")

print("=" * 60)

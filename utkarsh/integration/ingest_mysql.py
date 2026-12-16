
import os
DATABASE_NAME = os.getenv("RENEWABLE_DB", "renewable_energy_db")

import json
import subprocess
import getpass
import calendar
from datetime import datetime
from decimal import Decimal
from collections import Counter
import mysql.connector


CONTAINER = os.getenv("HADOOP_CONTAINER", "hadoop-master")
HDFS_BASE = os.getenv("RENEWABLE_HDFS_ROOT", "/project").rstrip("/") + "/utkarsh"

FILES = {
    "consumption": "EU27_Monthly_Electricity_Consumption.json",
    "generation": "EU27_Total_Electricity_Generation_2020_Latest.json",
    "prices": "europe_electricity_prices_2020_2026.json"
}



# READ HDFS DATA

def read_hdfs(filename):
    result = subprocess.run(
        [
            "sudo", "docker", "exec", CONTAINER,
            "hdfs", "dfs", "-cat",
            f"{HDFS_BASE}/{filename}"
        ],
        capture_output=True,
        text=True,
        check=True
    )

    data = json.loads(result.stdout, parse_float=Decimal)

    if not isinstance(data, list):
        raise ValueError(f"Expected JSON list: {filename}")

    return data


# VALIDATION FUNCTIONS

def numeric(value, multiplier=1, nonnegative=False):

    if value is None or value == "":
        return None

    if isinstance(value, bool):
        raise ValueError("Unexpected boolean value")

    number = Decimal(str(value))

    if not number.is_finite():
        raise ValueError(f"Invalid numeric value: {value}")

    if nonnegative and number < 0:
        raise ValueError(f"Unexpected negative value: {value}")

    return number * Decimal(multiplier)


def country_name(value):

    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing country name")

    return value.strip()


def monthly_date(value, date_format, year, month=None):

    date = datetime.strptime(value, date_format).date()

    if date.day != 1 or date.year != int(year):
        raise ValueError(f"Inconsistent date: {value}")

    if month is not None:

        valid_months = {
            calendar.month_name[date.month],
            calendar.month_abbr[date.month],
            date.strftime("%b %Y"),
            date.strftime("%B %Y")
        }

        if str(month).strip() not in valid_months:
            raise ValueError(f"Inconsistent month: {month}")

    return date


def check_duplicates(rows, name):

    seen = set()

    for row in rows:

        key = (row[0].casefold(), row[1])

        if key in seen:
            raise ValueError(
                f"Duplicate country/month in {name}: {key}"
            )

        seen.add(key)


# LOAD DATASETS

print("Reading datasets from HDFS...")

datasets = {}

for name, filename in FILES.items():

    datasets[name] = read_hdfs(filename)

    count = len(datasets[name])

    print(f"{name}: {count} records")

    if count == 0:
        raise ValueError(
            f"Empty dataset: {name}"
        )


# TRANSFORM CONSUMPTION

consumption_rows = []

for record in datasets["consumption"]:

    if record["Unit"] != "GWh":
        raise ValueError("Unexpected consumption unit")

    consumption_rows.append((
        country_name(record["Country"]),
        monthly_date(
            record["Date"],
            "%Y-%m",
            record["Year"],
            record["Month"]
        ),
        numeric(
            record["Electricity_Available_for_Final_Consumption_GWh"],
            1000,
            nonnegative=True
        )
    ))


# TRANSFORM MONTHLY GENERATION

generation_rows = []

for record in datasets["generation"]:

    if record["Unit"] != "GWh":
        raise ValueError("Unexpected generation unit")

    generation_rows.append((
        country_name(record["Country"]),
        monthly_date(
            record["Date"],
            "%d-%m-%Y",
            record["Year"],
            record["Month"]
        ),
        numeric(
            record["Total_Net_Electricity_Generation_GWh"],
            1000
        ),
        record.get("Observation_Flag") or None
    ))


# TRANSFORM ELECTRICITY PRICES

price_rows = []
currency_counts = Counter()
currency_conflicts = 0

for record in datasets["prices"]:

    country = country_name(record["country"])
    original_currency = record["currency"]
    original_unit = record["unit"]

    market_information = None

    if original_unit in ("€/MWh", "EUR/MWh"):

        if original_currency != "EUR":
            raise ValueError(
                f"Unexpected currency conflict: {record}"
            )

        currency = "EUR"
        price_unit = "EUR/MWh"

    elif original_unit in ("£/MWh", "GBP/MWh"):

        if country != "United Kingdom":
            raise ValueError(
                f"Unexpected GBP country: {country}"
            )

        if original_currency not in ("EUR", "GBP"):
            raise ValueError(
                f"Unexpected UK currency: {original_currency}"
            )

        currency = "GBP"
        price_unit = "GBP/MWh"

        if original_currency != currency:

            currency_conflicts += 1

            market_information = (
                f"Currency conflict: original currency "
                f"{original_currency}; original unit "
                f"{original_unit}. GBP inferred from unit. "
                "Unverified. No currency conversion performed."
            )

    else:
        raise ValueError(
            f"Unsupported price unit: {original_unit}"
        )

    currency_counts[currency] += 1

    price_rows.append((
        country,
        monthly_date(
            record["date"],
            "%Y-%m-%d",
            record["year"],
            record["month"]
        ),
        numeric(record["electricity_price"]),
        currency,
        price_unit,
        numeric(record.get("fuel_cost")),
        numeric(record.get("carbon_cost")),
        market_information
    ))


# VALIDATE ALL DATASETS

check_duplicates(consumption_rows, "consumption")
check_duplicates(generation_rows, "generation")
check_duplicates(price_rows, "prices")

countries = sorted({
    row[0]
    for rows in [
        consumption_rows,
        generation_rows,
        price_rows
    ]
    for row in rows
})

if sum(currency_counts.values()) != len(price_rows):
    raise ValueError("Currency count mismatch")

print("\nValidation successful.")
print("Countries identified:", len(countries))

for currency, count in currency_counts.items():
    print(f"{currency} price records: {count}")

print("Documented currency conflicts:", currency_conflicts)

for name, rows in [
    ("consumption", consumption_rows),
    ("generation", generation_rows),
    ("prices", price_rows)
]:
    print(
        f"{name} missing main values:",
        sum(row[2] is None for row in rows)
    )


# CONNECT TO MYSQL

connection = mysql.connector.connect(
    host=os.getenv("MYSQL_HOST", "127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER", "root"),
    password=(os.environ["RENEWABLE_MYSQL_PASSWORD"] if "RENEWABLE_MYSQL_PASSWORD" in os.environ else getpass.getpass("MySQL password: ")),
    database=DATABASE_NAME,
    charset="utf8mb4",
    autocommit=False
)

cursor = connection.cursor()


def count_records(table):

    cursor.execute(f"SELECT COUNT(*) FROM {table}")

    return cursor.fetchone()[0]


def get_source_id(source_name):

    cursor.execute(
        """
        SELECT source_id, collected_by
        FROM data_sources
        WHERE source_name = %s
        """,
        (source_name,)
    )

    results = cursor.fetchall()

    if len(results) > 1:
        raise ValueError(f"Duplicate source: {source_name}")

    if results:

        if results[0][1] != "Utkarsh":
            raise ValueError("Conflicting source attribution")

        return results[0][0]

    cursor.execute(
        """
        INSERT INTO data_sources
        (source_name, website_url, collected_by)
        VALUES (%s, %s, %s)
        """,
        (source_name, None, "Utkarsh")
    )

    return cursor.lastrowid


# INSERT DATA INTO MYSQL

try:

    cursor.execute(
        "SET SESSION sql_mode = "
        "'STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION'"
    )

    original_projects = count_records("energy_projects")
    original_generation = count_records("energy_generation")
    original_media = count_records("media")

    target_tables = {
        "electricity_consumption": len(consumption_rows),
        "monthly_electricity_generation": len(generation_rows),
        "electricity_prices": len(price_rows)
    }

    # Prevent duplicate ingestion

    for table in target_tables:

        if count_records(table) != 0:
            raise ValueError(
                f"{table} already contains records. "
                "Stopping to prevent duplicate ingestion."
            )

    # Verify transactional table engines

    required_tables = [
        "countries",
        "data_sources",
        *target_tables
    ]

    placeholders = ",".join(["%s"] * len(required_tables))

    cursor.execute(
        f"""
        SELECT TABLE_NAME, ENGINE
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
        AND TABLE_NAME IN ({placeholders})
        """,
        tuple(required_tables)
    )

    engines = dict(cursor.fetchall())

    for table in required_tables:

        if engines.get(table) != "InnoDB":
            raise ValueError(
                f"Missing or non-transactional table: {table}"
            )

    # Insert shared countries

    cursor.executemany(
        """
        INSERT INTO countries (country_name)
        VALUES (%s)
        ON DUPLICATE KEY UPDATE
        country_name = country_name
        """,
        [(country,) for country in countries]
    )

    # Register data sources

    consumption_source = get_source_id(
        "EU27 Monthly Electricity Consumption"
    )

    generation_source = get_source_id(
        "EU27 Total Electricity Generation"
    )

    price_source = get_source_id(
        "Europe Electricity Prices 2020-2026"
    )

    # Insert consumption

    cursor.executemany(
        """
        INSERT INTO electricity_consumption (
            country_name,
            date,
            electricity_consumption_mwh,
            source_id
        )
        VALUES (%s, %s, %s, %s)
        """,
        [
            (*row, consumption_source)
            for row in consumption_rows
        ]
    )

    print("Consumption inserted:", cursor.rowcount)

    # Insert monthly generation

    cursor.executemany(
        """
        INSERT INTO monthly_electricity_generation (
            country_name,
            date,
            total_generation_mwh,
            observation_flag,
            source_id
        )
        VALUES (%s, %s, %s, %s, %s)
        """,
        [
            (*row, generation_source)
            for row in generation_rows
        ]
    )

    print("Monthly generation inserted:", cursor.rowcount)

    # Insert electricity prices

    cursor.executemany(
        """
        INSERT INTO electricity_prices (
            country_name,
            date,
            electricity_price,
            currency,
            price_unit,
            fuel_cost,
            carbon_cost,
            market_information,
            source_id
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        [
            (*row, price_source)
            for row in price_rows
        ]
    )

    print("Electricity prices inserted:", cursor.rowcount)

    # Verify inserted record counts

    for table, expected in target_tables.items():

        actual = count_records(table)

        if actual != expected:
            raise ValueError(
                f"{table}: expected {expected}, found {actual}"
            )

    # Verify stored currencies

    cursor.execute(
        """
        SELECT currency, COUNT(*)
        FROM electricity_prices
        GROUP BY currency
        """
    )

    stored_currencies = dict(cursor.fetchall())

    if stored_currencies != dict(currency_counts):
        raise ValueError("Stored currency counts do not match")

    # Protect existing datasets

    if count_records("energy_projects") != original_projects:
        raise ValueError("Project record count changed")

    if count_records("energy_generation") != original_generation:
        raise ValueError("Lucia's record count changed")

    if count_records("media") != original_media:
        raise ValueError("Media record count changed")

    connection.commit()

    print("\n===== INGESTION SUCCESSFUL =====")
    print("Electricity consumption:", len(consumption_rows))
    print("Monthly electricity generation:", len(generation_rows))
    print("Electricity prices:", len(price_rows))
    print("EUR price records:", currency_counts["EUR"])
    print("GBP price records:", currency_counts["GBP"])
    print("Documented currency conflicts:", currency_conflicts)
    print("Total new records:", sum(target_tables.values()))
    print("Existing datasets preserved.")
    print(f"Database: {DATABASE_NAME}")

except Exception as error:

    connection.rollback()

    print("\n===== INGESTION FAILED =====")
    print("All uncommitted changes rolled back.")
    print(error)

    raise

finally:

    cursor.close()
    connection.close()

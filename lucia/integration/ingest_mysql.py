
import os
DATABASE_NAME = os.getenv("RENEWABLE_DB", "renewable_energy_db")

import json
import subprocess
import getpass
from decimal import Decimal
import mysql.connector

CONTAINER = os.getenv("HADOOP_CONTAINER", "hadoop-master")
HDFS_BASE = os.getenv("RENEWABLE_HDFS_ROOT", "/project").rstrip("/") + "/lucia/data"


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

    return [
        json.loads(line, parse_float=Decimal)
        for line in result.stdout.splitlines()
        if line.strip()
    ]


def convert(value, multiplier):

    if value is None:
        return None

    number = Decimal(str(value))

    if not number.is_finite():
        raise ValueError(f"Invalid number: {value}")

    return number * multiplier


# Read datasets directly from HDFS
print("Reading Lucia's datasets from HDFS...")

records = read_hdfs("energy_generation.jsonl")
type_records = read_hdfs("energy_types.jsonl")

print("Generation records:", len(records))
print("Energy type records:", len(type_records))

if not records:
    raise ValueError("Generation dataset is empty")
assert len(type_records) == 4

# Validate energy types and units
energy_types = {
    r["energy_type"] for r in type_records
}

for record in type_records:

    assert record["capacity_unit"] == "GW"
    assert record["generation_unit"] == "TWh"

countries = sorted({
    r["country"] for r in records
})

# Validate records and detect duplicates
seen = set()

for record in records:

    assert record["energy_type"] in energy_types
    assert record["source"] == "worldpowermonitor"
    assert record["country"].strip()
    assert isinstance(record["year"], int)

    key = (
        record["country"],
        record["year"],
        record["energy_type"],
        record["source"]
    )

    if key in seen:
        raise ValueError(f"Duplicate record: {key}")

    seen.add(key)

    for field in [
        "installed_capacity_gw",
        "generation_twh",
        "share_pct"
    ]:
        value = convert(record[field], 1)

        if value is not None and value < 0:
            raise ValueError(f"Negative value: {record}")

        if field == "share_pct":
            if value is not None and value > 100:
                raise ValueError(f"Invalid percentage: {record}")

print("Dataset validation successful.")
print("Unique countries:", len(countries))

# Connect to MySQL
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

try:

    # Insert countries without duplicates
    cursor.executemany(
        """
        INSERT INTO countries (country_name)
        VALUES (%s)
        ON DUPLICATE KEY UPDATE
        country_name = country_name
        """,
        [(country,) for country in countries]
    )

    print("Countries processed:", len(countries))

    # Insert energy types without duplicates
    cursor.executemany(
        """
        INSERT INTO energy_types (energy_type)
        VALUES (%s)
        ON DUPLICATE KEY UPDATE
        energy_type = energy_type
        """,
        [(energy,) for energy in sorted(energy_types)]
    )

    print("Energy types processed:", len(energy_types))

    # Register Lucia's data source
    cursor.execute(
        """
        SELECT source_id
        FROM data_sources
        WHERE source_name = %s
        """,
        ("worldpowermonitor",)
    )

    existing = cursor.fetchall()

    if len(existing) > 1:
        raise ValueError("Duplicate data source found.")

    if existing:
        source_id = existing[0][0]

    else:
        cursor.execute(
            """
            INSERT INTO data_sources (
                source_name,
                website_url,
                collected_by
            )
            VALUES (%s, %s, %s)
            """,
            ("worldpowermonitor", None, "Lucia")
        )

        source_id = cursor.lastrowid

    # Prevent duplicate ingestion
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM energy_generation
        WHERE source_id = %s
        """,
        (source_id,)
    )

    if cursor.fetchone()[0] != 0:
        raise ValueError(
            "Lucia's source already contains records. "
            "Ingestion stopped to prevent duplicates."
        )

    # Transform records into MySQL format
    rows = []

    for record in records:

        rows.append((
            record["country"],
            record["year"],
            record["energy_type"],
            convert(record["installed_capacity_gw"], 1000),
            convert(record["generation_twh"], 1000000),
            convert(record["share_pct"], 1),
            source_id,
            None
        ))

    # Insert energy generation records
    cursor.executemany(
        """
        INSERT INTO energy_generation (
            country_name,
            year,
            energy_type,
            installed_capacity_mw,
            electricity_generation_mwh,
            renewable_percentage,
            source_id,
            source_url
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        rows
    )

    # Verify inserted records
    cursor.execute(
        """
        SELECT COUNT(*)
        FROM energy_generation
        WHERE source_id = %s
        """,
        (source_id,)
    )

    inserted = cursor.fetchone()[0]

    assert inserted == len(records)

    connection.commit()

    print("\n===== INGESTION SUCCESSFUL =====")
    print("Collected by: Lucia")
    print("Countries processed:", len(countries))
    print("Energy types processed:", len(energy_types))
    print("Generation records inserted:", inserted)
    print("Capacity converted: GW to MW")
    print("Generation converted: TWh to MWh")
    print(f"Database: {DATABASE_NAME}")

except Exception as error:

    connection.rollback()

    print("\nINGESTION FAILED")
    print("All uncommitted changes rolled back.")
    print("Error:", error)

    raise

finally:

    cursor.close()
    connection.close()


import os
DATABASE_NAME = os.getenv("RENEWABLE_DB", "renewable_energy_db")

import json
import subprocess
import getpass
import mysql.connector

CONTAINER = os.getenv("HADOOP_CONTAINER", "hadoop-master")
HDFS_BASE = os.getenv("RENEWABLE_HDFS_ROOT", "/project").rstrip("/") + "/anzar"

HDFS_FILE = (
    HDFS_BASE + "/processed/energy_projects.jsonl"
)

SOURCES = {
    "ENERTRAG": "https://enertrag.com",
    "Nadara": "https://nadara.com"
}

# Read dataset directly from HDFS
print("Reading dataset from HDFS...")

result = subprocess.run(
    [
        "sudo", "docker", "exec", CONTAINER,
        "hdfs", "dfs", "-cat", HDFS_FILE
    ],
    capture_output=True,
    text=True,
    check=True
)

records = [
    json.loads(line)
    for line in result.stdout.splitlines()
    if line.strip()
]

# Validate dataset
assert records, "Project dataset is empty"
assert all(r["capacity_mw"] is not None for r in records)
assert all("company" not in r for r in records)

print("Records loaded:", len(records))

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

    # Prevent duplicate ingestion
    cursor.execute(
        "SELECT COUNT(*) FROM energy_projects"
    )

    if cursor.fetchone()[0] != 0:
        raise ValueError(
            "energy_projects is not empty. "
            "Ingestion stopped to prevent duplicates."
        )

    # Insert countries
    countries = sorted({
        r["country"] for r in records
    })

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

    # Insert energy types
    energy_types = sorted({
        r["energy_type"] for r in records
    })

    cursor.executemany(
        """
        INSERT INTO energy_types (energy_type)
        VALUES (%s)
        ON DUPLICATE KEY UPDATE
        energy_type = energy_type
        """,
        [(energy,) for energy in energy_types]
    )

    print("Energy types processed:", len(energy_types))

    # Insert or retrieve data sources
    source_ids = {}

    for name, website in SOURCES.items():

        cursor.execute(
            """
            SELECT source_id
            FROM data_sources
            WHERE source_name = %s
            """,
            (name,)
        )

        existing = cursor.fetchall()

        if len(existing) > 1:
            raise ValueError(
                f"Duplicate data source: {name}"
            )

        if existing:
            source_ids[name] = existing[0][0]

        else:
            cursor.execute(
                """
                INSERT INTO data_sources
                (source_name, website_url, collected_by)
                VALUES (%s, %s, %s)
                """,
                (name, website, "Anzar")
            )

            source_ids[name] = cursor.lastrowid

    print("Data sources processed:", len(source_ids))

    # Insert energy projects and media references
    project_count = 0
    media_count = 0

    for record in records:

        cursor.execute(
            """
            INSERT INTO energy_projects (
                project_name,
                country_name,
                capacity_mw,
                energy_type,
                project_status,
                source_id,
                source_url
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                record["project_name"],
                record["country"],
                record["capacity_mw"],
                record["energy_type"],
                record.get("project_status"),
                source_ids[record["source_name"]],
                record["source_url"]
            )
        )

        project_id = cursor.lastrowid
        project_count += 1

        # Insert image metadata
        for img in record.get("images", []):

            file_name = img["file_name"]

            source_folder = record["source_name"].lower()

            hdfs_path = (
                f"{HDFS_BASE}/media/images/"
                f"{source_folder}/{file_name}"
            )

            cursor.execute(
                """
                INSERT INTO media (
                    project_id,
                    media_type,
                    file_name,
                    original_url,
                    hdfs_path
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    project_id,
                    "image",
                    file_name,
                    img["original_url"],
                    hdfs_path
                )
            )

            media_count += 1

    # Verify before committing
    assert project_count == len(records)
    assert media_count == sum(len(r["images"]) for r in records)

    cursor.execute(
        "SELECT COUNT(*) FROM energy_projects"
    )

    assert cursor.fetchone()[0] == len(records)

    # Save all changes
    connection.commit()

    print("\n===== INGESTION SUCCESSFUL =====")
    print("Countries processed:", len(countries))
    print("Energy types processed:", len(energy_types))
    print("Data sources processed:", len(source_ids))
    print("Energy projects inserted:", project_count)
    print("Media references inserted:", media_count)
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

import csv
import os
import re
from getpass import getpass
from pathlib import Path

import mysql.connector


BASE = Path(__file__).resolve().parent

SQL_FILE = BASE / "analysis_queries.sql"
RESULTS = BASE / "results"

DATABASE = os.getenv(
    "RENEWABLE_DB",
    "renewable_energy_pipeline_test"
)

RESULTS.mkdir(parents=True, exist_ok=True)

connection = mysql.connector.connect(
    host=os.getenv("MYSQL_HOST", "127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER", "root"),
    password=(os.environ["RENEWABLE_MYSQL_PASSWORD"] if "RENEWABLE_MYSQL_PASSWORD" in os.environ else getpass("MySQL password: ")),
    database=DATABASE,
)

cursor = connection.cursor()

print("=" * 60)
print("AUTOMATED RENEWABLE ENERGY ANALYSIS")
print("Database:", DATABASE)
print("=" * 60)

sql = SQL_FILE.read_text(encoding="utf-8")

queries = [
    statement.strip()
    for statement in sql.split(";")
    if statement.strip()
]

try:

    cursor.execute("START TRANSACTION READ ONLY")

    for index, query in enumerate(queries, 1):

        match = re.match(
            r"--\s*(Q\d+)\s+(.*)",
            query
        )

        if match:
            name = match.group(1)
            description = match.group(2)
        else:
            name = f"Q{index}"
            description = f"Query {index}"

        print("\n" + "=" * 60)
        print(name, description)
        print("=" * 60)

        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        rows = cursor.fetchall()

        output = RESULTS / f"{name}.csv"

        with output.open(
            "w",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.writer(file)

            writer.writerow(columns)
            writer.writerows(rows)

        print(" | ".join(columns))

        for row in rows:

            print(" | ".join(
                str(value) for value in row
            ))

        print("\nRecords returned:", len(rows))
        print("Saved:", output)

    print("\n===== ANALYSIS COMPLETE =====")
    print("Queries executed:", len(queries))

finally:

    connection.rollback()

    cursor.close()
    connection.close()

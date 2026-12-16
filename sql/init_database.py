import os
import re
from pathlib import Path
from getpass import getpass

import mysql.connector


BASE = Path(__file__).resolve().parent
SCHEMA = BASE / "schema.sql"

DATABASE = os.getenv(
    "RENEWABLE_DB",
    "renewable_energy_pipeline_test"
)

if not re.fullmatch(
    r"renewable_energy_pipeline_[A-Za-z0-9_]+",
    DATABASE
):
    raise ValueError(
        "Only pipeline testing databases are allowed."
    )

if len(DATABASE) > 64:
    raise ValueError("Database name is too long")

schema = SCHEMA.read_text(encoding="utf-8")

tables = re.findall(
    r"CREATE TABLE `[^`]+`\s*\(.*?\)\s*ENGINE=.*?;",
    schema,
    flags=re.S | re.I
)

if len(tables) != 9:
    raise ValueError("Expected nine table definitions")

connection = mysql.connector.connect(
    host=os.getenv("MYSQL_HOST", "127.0.0.1"),
    port=int(os.getenv("MYSQL_PORT", "3306")),
    user=os.getenv("MYSQL_USER", "root"),
    password=(os.environ["RENEWABLE_MYSQL_PASSWORD"] if "RENEWABLE_MYSQL_PASSWORD" in os.environ else getpass("MySQL password: ")),
)

cursor = connection.cursor()

try:

    print("Creating database:", DATABASE)

    cursor.execute(
        f"CREATE DATABASE `{DATABASE}` "
        "CHARACTER SET utf8mb4 "
        "COLLATE utf8mb4_0900_ai_ci"
    )

    cursor.execute(f"USE `{DATABASE}`")

    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")

    for statement in tables:

        statement = re.sub(
            r"\bAUTO_INCREMENT=\d+\s*",
            "",
            statement
        )

        cursor.execute(statement)

    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")

    connection.commit()

    cursor.execute("SHOW TABLES")

    created_tables = cursor.fetchall()

    print("\n===== DATABASE INITIALIZED =====")

    for table in created_tables:
        print(table[0])

    print("Total tables:", len(created_tables))

finally:

    cursor.close()
    connection.close()

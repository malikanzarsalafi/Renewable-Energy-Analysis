import os
import json
import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent

HDFS_ROOT = os.getenv(
    "RENEWABLE_HDFS_ROOT", "/project"
).rstrip("/")

CONTAINER = os.getenv("HADOOP_CONTAINER", "hadoop-master")

FILES = [
    (
        "lucia/output/lucia/energy_generation.jsonl",
        "lucia/data/energy_generation.jsonl"
    ),
    (
        "lucia/output/lucia/energy_types.jsonl",
        "lucia/data/energy_types.jsonl"
    ),
    (
        "utkarsh/Outputs/EU27_Monthly_Electricity_Consumption.json",
        "utkarsh/EU27_Monthly_Electricity_Consumption.json"
    ),
    (
        "utkarsh/Outputs/EU27_Total_Electricity_Generation_2020_Latest.json",
        "utkarsh/EU27_Total_Electricity_Generation_2020_Latest.json"
    ),
    (
        "utkarsh/Outputs/europe_electricity_prices_2020_2026.json",
        "utkarsh/europe_electricity_prices_2020_2026.json"
    )
]


def hdfs(*args, **kwargs):

    return subprocess.run(
        [
            "sudo", "docker", "exec", "-i",
            CONTAINER, "hdfs", "dfs", *args
        ],
        check=True,
        **kwargs
    )


print("===== VALIDATING LOCAL DATASETS =====")

for local, destination in FILES:

    path = ROOT / local

    if not path.is_file():
        raise FileNotFoundError(path)

    if path.suffix == ".jsonl":
        records = [
            json.loads(line)
            for line in path.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]
    else:
        records = json.loads(
            path.read_text(encoding="utf-8")
        )

    if not isinstance(records, list) or not records:
        raise ValueError(f"Invalid or empty dataset: {path}")

    if not all(isinstance(r, dict) for r in records):
        raise ValueError(f"Invalid records: {path}")

    if path.name == "energy_generation.jsonl":
        if any("month" in r for r in records):
            raise ValueError("Expected annual generation records")

    print(f"{path.name}: {len(records)} records")


print("\n===== TEAM HDFS UPLOAD =====")

for local, destination in FILES:

    path = ROOT / local
    target = f"{HDFS_ROOT}/{destination}"

    hdfs("-mkdir", "-p", target.rsplit("/", 1)[0])

    print("Uploading:", target)

    with path.open("rb") as file:
        hdfs("-put", "-f", "-", target, stdin=file)

    local_hash = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    uploaded = hdfs(
        "-cat", target,
        stdout=subprocess.PIPE
    ).stdout

    hdfs_hash = hashlib.sha256(uploaded).hexdigest()

    if local_hash != hdfs_hash:
        raise ValueError(f"Checksum mismatch: {target}")

    print("Verified: SHA-256 matches")

print("\n===== TEAM UPLOAD SUCCESSFUL =====")

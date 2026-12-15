import json
from pathlib import Path
from collections import Counter

INPUT = Path("output/nadara_records.jsonl")
OUTPUT = Path("output/nadara_cleaned.jsonl")

with INPUT.open(encoding="utf-8") as f:
    records = [json.loads(line) for line in f]

corrections = {
    "2499": {
        "country": "United States",
        "energy_type": "Solar + Storage",
        "project_status": "Operational"
    },
    "2581": {
        "country": "Italy",
        "energy_type": "Solar + Biomass",
        "project_status": "Operational"
    },
    "2536": {
        "capacity": "17 MW"
    }
}

recovered = 0

for record in records:
    project_id = record["source_project_id"]

    if project_id in corrections:
        for field, value in corrections[project_id].items():
            if not record.get(field):
                record[field] = value
                recovered += 1
                print(
                    record["project_name"],
                    "|", field, "|", value
                )

with OUTPUT.open("w", encoding="utf-8") as f:
    for record in records:
        f.write(json.dumps(
            record, ensure_ascii=False
        ) + "\n")

print("\n===== CLEANING SUMMARY =====")
print("Total records:", len(records))
print("Recovered values:", recovered)

print("\n===== MISSING VALUES =====")

for field in [
    "project_name", "country", "company",
    "capacity", "energy_type",
    "project_status", "images"
]:
    print(field, ":", sum(
        not r.get(field) for r in records
    ))

print("\n===== ENERGY TYPES =====")

for name, count in Counter(
    r["energy_type"] for r in records
).most_common():
    print(name, ":", count)

print("\nOutput:", OUTPUT)

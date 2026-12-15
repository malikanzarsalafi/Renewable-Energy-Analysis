import json
from collections import Counter
from pathlib import Path

INPUT = Path("output/enertrag_validated.jsonl")
OUTPUT = Path("output/enertrag_cleaned.jsonl")
REPORT = Path("output/enertrag_cleaning_report.json")

wind_projects = {
    "Pliboux",
    "La Lys",
    "Dyé",
    "Croix Guingal",
    "Château Garnier",
    "Chaourse",
    "Vallée de Moÿ",
    "Villebois",
    "Terre-Plaine",
    "Moulin Wable",
    "Marville",
    "Luce 2",
    "Luce 1",
    "Lacaune",
    "La Motte",
    "Fricamps"
}

energy_mapping = {
    name: "Wind" for name in wind_projects
}

energy_mapping["Bagatelle"] = "Solar"

with INPUT.open(encoding="utf-8") as f:
    records = [
        json.loads(line)
        for line in f if line.strip()
    ]

changes = []

for record in records:
    name = record["project_name"]

    if (
        record["country"] == "France"
        and record.get("energy_type") is None
        and name in energy_mapping
    ):
        value = energy_mapping[name]

        changes.append({
            "project_name": name,
            "field": "energy_type",
            "old_value": None,
            "new_value": value,
            "source_url": record["source_url"],
            "evidence": "Previously scraped webpage metadata"
        })

        record["energy_type"] = value


# Recover company names from verified metadata

for record in records:
    if (
        record["country"] == "France"
        and record["project_name"] in energy_mapping
        and record.get("company") is None
    ):
        changes.append({
            "project_name": record["project_name"],
            "field": "company",
            "old_value": None,
            "new_value": "ENERTRAG France",
            "source_url": record["source_url"],
            "evidence": "Project association confirmed by webpage metadata"
        })

        record["company"] = "ENERTRAG France"


# Recover project statuses from verified metadata

operational_projects = {
    "Moulin Wable": 2019,
    "Luce 1": 2022,
    "Lacaune": 2018,
    "La Motte": 2010,
    "Bagatelle": 2025
}

for record in records:
    name = record["project_name"]

    if (
        record["country"] == "France"
        and name in operational_projects
        and record.get("project_status") is None
    ):
        changes.append({
            "project_name": name,
            "field": "project_status",
            "old_value": None,
            "new_value": "Operational",
            "source_url": record["source_url"],
            "evidence": f"In service since {operational_projects[name]}, according to webpage metadata"
        })

        record["project_status"] = "Operational"


# Standardize capacity measurements

capacity_exceptions = {
    "Wind farm Dunowo, Poland": {
        "value": 186.0,
        "unit": "MW",
        "quality_flag": "conflicting_values"
    },
    "Brandenburg eSAF": {
        "value": 30000.0,
        "unit": "t/a",
        "quality_flag": "annual_production"
    },
    "PV-Feld Nechlin": {
        "value": 0.876,
        "unit": "MWp",
        "quality_flag": "peak_capacity"
    },
    "Brüssower See PV array": {
        "value": 0.876,
        "unit": "MWp",
        "quality_flag": "conflicting_values"
    }
}

for record in records:
    name = record["project_name"]
    capacity = record["capacity"]
    old_capacity = capacity.copy()

    if name in capacity_exceptions:
        capacity.update(capacity_exceptions[name])

    elif capacity.get("mw") is not None:
        capacity.update({
            "value": capacity["mw"],
            "unit": "MW",
            "quality_flag": "valid"
        })

    else:
        capacity.update({
            "value": None,
            "unit": None,
            "quality_flag": "unresolved"
        })

    changes.append({
        "project_name": name,
        "field": "capacity",
        "old_value": old_capacity,
        "new_value": capacity.copy(),
        "source_url": record["source_url"],
        "evidence": "Capacity measurement standardization"
    })


# Merge verified duplicate projects

primary = next(
    r for r in records
    if r["project_name"] == "Villebois"
    and r["country"] == "France"
)

duplicate = next(
    r for r in records
    if r["project_name"] == "LA VILLE-AUX-BOIS-LÈS-DIZY"
    and r["country"] == "France"
)

assert primary["capacity"]["mw"] == duplicate["capacity"]["mw"]
assert primary["energy_type"] == duplicate["energy_type"]

for field in ["company", "project_status"]:
    if primary.get(field) and duplicate.get(field):
        assert primary[field] == duplicate[field], field
    elif not primary.get(field):
        primary[field] = duplicate.get(field)

primary["images"] = list(dict.fromkeys(
    primary["images"] + duplicate["images"]
))

changes.append({
    "field": "duplicate_project",
    "action": "merged",
    "retained_project": primary["project_name"],
    "removed_record": duplicate,
    "retained_source_url": primary["source_url"],
    "evidence": "Same Villebois wind farm, location, 8 MW capacity and 2016 commissioning year"
})

records.remove(duplicate)

with OUTPUT.open("w", encoding="utf-8") as f:
    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

report = {
    "total_records": len(records),
    "total_changes": len(changes),
    "missing_project_statuses": sum(
        r.get("project_status") is None for r in records
    ),
    "missing_companies": sum(
        r.get("company") is None for r in records
    ),
    "missing_energy_types": sum(
        r.get("energy_type") is None for r in records
    ),
    "changes": changes
}

with REPORT.open("w", encoding="utf-8") as f:
    json.dump(report, f, indent=4, ensure_ascii=False)

print("===== CLEANING RESULTS =====")
print("Total records:", len(records))
print("Recovered energy types:", sum(
    c["field"] == "energy_type" for c in changes
))
print("Recovered companies:", sum(
    c["field"] == "company" for c in changes
))
print("Missing companies:", report["missing_companies"])
print("Missing energy types:", report["missing_energy_types"])

print("\n===== ENERGY TYPES =====")

for value, count in Counter(
    r["energy_type"] for r in records
).most_common():
    print(f"{value}: {count}")

print("\nCleaned dataset:", OUTPUT)
print("Cleaning report:", REPORT)

print("\n===== PROJECT STATUS =====")

for value, count in Counter(
    r["project_status"] for r in records
).most_common():
    print(f"{value}: {count}")

print("Recovered statuses:", sum(
    c["field"] == "project_status" for c in changes
))

print("Missing statuses:", report["missing_project_statuses"])

print("\n===== CAPACITY QUALITY =====")

for value, count in Counter(
    r["capacity"]["quality_flag"] for r in records
).most_common():
    print(f"{value}: {count}")

print("\n===== CAPACITY UNITS =====")

for value, count in Counter(
    r["capacity"]["unit"] for r in records
).most_common():
    print(f"{value}: {count}")

print("\n===== DUPLICATE CLEANING =====")
print("Original records:", 70)
print("Merged duplicates:", 1)
print("Remaining records:", len(records))

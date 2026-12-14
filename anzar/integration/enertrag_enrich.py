import json
import re
from pathlib import Path
from collections import Counter

INPUT = Path("output/enertrag_cards.jsonl")
OUTPUT = Path("output/enertrag_final.jsonl")

GERMAN_LOCATIONS = {
    "Anklam",
    "Bertikow",
    "Bonnhagen",
    "Gramzow",
    "Iserlohn",
    "Kassow",
    "Lausitz",
    "Lusatia",
    "Lübs",
    "Lüssow",
    "Matteshöhe",
    "Nechlin",
    "Nordkirchen",
    "Oberhavel (Oranienburg)",
    "Oschersleben",
    "Osterweddingen",
    "Pasewalk",
    "Penkun",
    "Prenzlau North",
    "Ramelsloh",
    "Ramin",
    "Rosow",
    "Schwedt, Brandenburg",
    "Schönfeld"
}


def identify_country(record):

    url = record["source_url"].lower()
    location = record.get("location") or ""

    if "/french-projects/" in url:
        return "France"

    if location in GERMAN_LOCATIONS:
        return "Germany"

    if location in [
        "Poland", "Namibia", "Uruguay",
        "France", "Germany", "Vietnam",
        "Ghana", "South Africa"
    ]:
        return location

    return None


def identify_energy(record):

    url = record["source_url"].lower()
    name = record["project_name"].lower()

    categories = {
        "/wind-energy-projects/": "Wind",
        "/photovoltaic-projects/": "Solar",
        "/hydrogen-projects/": "Hydrogen",
        "/battery-storage-projects/": "Battery Storage"
    }

    for category, energy in categories.items():
        if category in url:
            return energy

    if any(word in name for word in [
        "hydrogen", "electrolysis"
    ]):
        return "Hydrogen"

    if any(word in name for word in [
        "battery", "bess"
    ]):
        return "Battery Storage"

    if any(word in name for word in [
        "solar", "photovoltaic", "pv field"
    ]):
        return "Solar"

    if any(word in name for word in [
        "wind", "windpark", "wind farm"
    ]):
        return "Wind"

    return None


def normalize_capacity(value):

    if not value:
        return None

    match = re.fullmatch(
        r"(\d+(?:[.,]\d+)?)\s*(kW|MW|GW)",
        value.strip(),
        re.I
    )

    if not match:
        return None

    number = float(
        match.group(1).replace(",", ".")
    )

    unit = match.group(2).lower()

    return round(number * {
        "kw": 0.001,
        "mw": 1,
        "gw": 1000
    }[unit], 6)


def normalize_status(value):

    if not value:
        return None

    statuses = {
        "in operation": "Operational",
        "operational": "Operational",
        "under construction": "Under Construction",
        "planned": "Planned",
        "completed": "Completed",
        "tba": None
    }

    return statuses.get(
        value.lower().strip(), value
    )


records = {}

for line in INPUT.read_text().splitlines():

    raw = json.loads(line)

    record = {
        "project_name": raw["project_name"],
        "country": identify_country(raw),
        "company": None,
        "capacity": {
            "original": raw.get("capacity"),
            "mw": normalize_capacity(
                raw.get("capacity")
            )
        },
        "energy_type": identify_energy(raw),
        "project_status": normalize_status(
            raw.get("project_status")
        ),
        "images": raw.get("images", []),
        "source_url": raw["source_url"]
    }

    records[record["source_url"]] = record


with OUTPUT.open("w", encoding="utf-8") as file:

    for record in records.values():

        file.write(
            json.dumps(
                record, ensure_ascii=False
            ) + "\n"
        )


print("\n===== DATASET SUMMARY =====")
print("Total records:", len(records))

print("\n===== COUNTRIES =====")

for key, count in Counter(
    r["country"] for r in records.values()
).items():
    print(key, ":", count)

print("\n===== ENERGY TYPES =====")

for key, count in Counter(
    r["energy_type"] for r in records.values()
).items():
    print(key, ":", count)

print("\n===== PROJECT STATUS =====")

for key, count in Counter(
    r["project_status"] for r in records.values()
).items():
    print(key, ":", count)

print("\n===== MISSING FIELDS =====")

for field in [
    "country",
    "company",
    "energy_type",
    "project_status",
    "images"
]:

    missing = sum(
        not r[field] for r in records.values()
    )

    print(field, ":", missing)

print("\n===== UNRESOLVED PROJECTS =====")

for record in records.values():

    if not record["country"] or not record["energy_type"]:

        print(
            record["project_name"],
            "| Country:", record["country"],
            "| Energy:", record["energy_type"]
        )

print("\nSaved to:", OUTPUT)

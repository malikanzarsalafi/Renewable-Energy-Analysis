import json
from pathlib import Path

INPUT = Path("output/nadara_cleaned.jsonl")
OUTPUT = Path("output/nadara_enriched.jsonl")

BASE = "https://nadara.com/media/transforms/"
LARGE = "_2800xAUTO_crop_center-center_none_ns/"
SMALL = "_780xAUTO_crop_center-center_none_ns/"

image_mapping = {
    "Ardrossan": [
        BASE + "UK/" + LARGE + "Ardrossan1.png"
    ],
    "Farr Wind Farm": [
        BASE + "Projects/" + LARGE +
        "cb10a0ab-922e-4913-800b-99c961994449.jpg",
        BASE + "Projects/" + LARGE +
        "IMG-20250125-WA0002.jpg"
    ],
    "Galawhistle": [
        BASE + "Projects/Galawhistle/" + LARGE +
        "Galawhistle_11.png"
    ],
    "Marmagne-La Grenouille": [
        BASE + "Projects/Marmagne-La-Grenouille/" +
        LARGE + "Ferme-agrivoltaïque-2.jpg",
        BASE + "Projects/Marmagne-La-Grenouille/" +
        LARGE + "Ferme-agrivoltaïque-1.jpg"
    ],
    "Minsca": [
        BASE + "UK/" + SMALL + "Minsca-site-location.png",
        BASE + "UK/" + SMALL + "Minsca-layout.png",
        BASE + "UK/" + SMALL + "Minsca-cumulative.png"
    ],
    "Novar": [
        BASE + "Projects/Novar/" + LARGE +
        "novar-project.jpg",
        BASE + "Projects/Novar/" +
        "_1400xAUTO_crop_center-center_none_ns/novar.jpg"
    ]
}

company_projects = {
    "Ardrossan",
    "Farr Wind Farm",
    "Lambrigg Wind Farm",
    "Feltwell",
    "Galawhistle",
    "Marmagne-La Grenouille",
    "Minsca",
    "Novar"
}

with INPUT.open(encoding="utf-8") as f:
    records = [json.loads(line) for line in f]

names = {r["project_name"] for r in records}

assert company_projects <= names
assert set(image_mapping) <= names

for record in records:
    name = record["project_name"]

    if name in company_projects:
        record["company"] = "Nadara"

    if name in image_mapping:
        record["images"] = image_mapping[name]

    if name in company_projects:
        print(
            name,
            "| Company:", record["company"],
            "| Images:", len(record["images"])
        )

with OUTPUT.open("w", encoding="utf-8") as f:
    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

print("\n===== ENRICHMENT SUMMARY =====")
print("Total projects:", len(records))

print("Projects with company:", sum(
    bool(r["company"]) for r in records
))

print("Projects with images:", sum(
    bool(r["images"]) for r in records
))

print("Total image references:", sum(
    len(r["images"]) for r in records
))

print("\n===== MISSING VALUES =====")

for field in [
    "project_name", "country", "company",
    "capacity", "energy_type",
    "project_status", "images"
]:
    print(field, ":", sum(
        not r.get(field) for r in records
    ))

print("\nOutput:", OUTPUT)

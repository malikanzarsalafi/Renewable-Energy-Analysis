import json
import re
import unicodedata
from pathlib import Path
from collections import Counter, defaultdict

SOURCES = {
    "ENERTRAG": Path("output/enertrag_dataset.jsonl"),
    "Nadara": Path("output/nadara_dataset.jsonl")
}

OUTPUT = Path("output/energy_projects.jsonl")
REPORT = Path("output/energy_projects_quality.json")

records = []

for source, path in SOURCES.items():

    with path.open(encoding="utf-8") as f:
        source_records = [
            json.loads(line) for line in f
        ]

    for record in source_records:
        record["source_name"] = source
        records.append(record)

    print(source, ":", len(source_records))


# Normalize names for duplicate detection
def normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )
    text = text.casefold()
    return re.sub(r"[\W_]+", " ", text).strip()


# Identify potential duplicate projects
groups = defaultdict(list)

for record in records:

    key = (
        normalize(record["project_name"]),
        normalize(record["country"])
    )

    groups[key].append(record)


duplicates = []

for key, group in groups.items():

    if len(group) > 1:
        duplicates.append([
            {
                "project_name": r["project_name"],
                "country": r["country"],
                "source_name": r["source_name"],
                "source_url": r["source_url"],
                "capacity": r["capacity"]
            }
            for r in group
        ])


# Save combined dataset
with OUTPUT.open("w", encoding="utf-8") as f:
    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )


# Generate combined quality report
report = {
    "total_records": len(records),

    "sources": dict(Counter(
        r["source_name"] for r in records
    )),

    "total_countries": len({
        r["country"] for r in records
    }),

    "countries": dict(Counter(
        r["country"] for r in records
    )),

    "energy_types": dict(Counter(
        r["energy_type"] for r in records
    )),

    "project_statuses": dict(Counter(
        r["project_status"] or "Unknown"
        for r in records
    )),

    "missing_values": {
        field: sum(
            not r.get(field) for r in records
        )
        for field in [
            "project_name",
            "country",
            "company",
            "energy_type",
            "project_status",
            "images"
        ]
    },

    "missing_original_capacity": sum(
        not r["capacity"].get("original")
        for r in records
    ),

    "missing_normalized_mw": sum(
        r["capacity"].get("mw") is None
        for r in records
    ),

    "total_image_references": sum(
        len(r["images"]) for r in records
    ),

    "unique_media_files": len({
        img["local_path"]
        for r in records
        for img in r["images"]
    }),

    "potential_duplicate_groups": len(duplicates),

    "potential_duplicates": duplicates
}

with REPORT.open("w", encoding="utf-8") as f:
    json.dump(
        report, f, indent=4, ensure_ascii=False
    )

print("\n===== COMBINED QUALITY REPORT =====")
print(json.dumps(report, indent=4, ensure_ascii=False))

print("\nCombined dataset:", OUTPUT)
print("Quality report:", REPORT)

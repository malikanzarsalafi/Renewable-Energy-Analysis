import json
import re
import math
import unicodedata
from pathlib import Path
from collections import Counter, defaultdict

SOURCES = {
    "ENERTRAG": Path("output/enertrag_dataset.jsonl"),
    "Nadara": Path("output/nadara_dataset.jsonl")
}

OUTPUT = Path("output/energy_projects.jsonl")
REPORT = Path("output/energy_projects_quality.json")

# Documented imputed capacities (MW)
IMPUTED_CAPACITIES = {
    ("ENERTRAG", "Wind farm Dunowo, Poland"): 186.0,
    ("ENERTRAG", "Brandenburg eSAF"): 100.0,
    ("ENERTRAG", "PV-Feld Nechlin"): 0.876,
    ("ENERTRAG", "Brüssower See PV array"): 44.5,
    ("Nadara", "Middleton"): 6.0,
    ("Nadara", "Quélouarn"): 12.0,
    ("Nadara", "Rende"): 17.0
}

records = []
imputed_records = []

# Merge and clean datasets
for source, path in SOURCES.items():

    with path.open(encoding="utf-8") as f:
        source_records = [
            json.loads(line)
            for line in f
            if line.strip()
        ]

    for record in source_records:

        capacity = record.get("capacity") or {}
        capacity_mw = capacity.get("mw")

        key = (source, record["project_name"])

        # Fill missing capacities
        if capacity_mw is None and key in IMPUTED_CAPACITIES:

            capacity_mw = IMPUTED_CAPACITIES[key]

            imputed_records.append({
                "project_name": record["project_name"],
                "source_name": source,
                "source_url": record["source_url"],
                "capacity_mw": capacity_mw,
                "verified": False
            })

        # Validate capacity
        if (
            capacity_mw is None
            or isinstance(capacity_mw, bool)
            or not isinstance(capacity_mw, (int, float))
            or not math.isfinite(capacity_mw)
            or capacity_mw < 0
        ):
            raise ValueError(
                f"Invalid capacity: {record['project_name']}"
            )

        cleaned_record = {
            "project_name": record["project_name"],
            "country": record["country"],
            "capacity_mw": capacity_mw,
            "energy_type": record["energy_type"],
            "project_status": record.get("project_status"),
            "images": record.get("images") or [],
            "source_name": source,
            "source_url": record["source_url"]
        }

        records.append(cleaned_record)

    print(source, ":", len(source_records))


# Normalize project names
def normalize(text):

    text = unicodedata.normalize("NFKD", text)

    text = "".join(
        c for c in text
        if not unicodedata.combining(c)
    )

    return re.sub(
        r"[\W_]+", " ", text.casefold()
    ).strip()


# Detect potential duplicates
groups = defaultdict(list)

for record in records:

    key = (
        normalize(record["project_name"]),
        normalize(record["country"])
    )

    groups[key].append(record)

duplicates = [
    group for group in groups.values()
    if len(group) > 1
]


# Validate dataset
assert len(records) == 326
assert all(r["capacity_mw"] is not None for r in records)
assert all("company" not in r for r in records)


# Calculate completeness
fields = list(records[0].keys())

missing_values = {
    field: sum(
        r.get(field) in (None, "", [], "Unknown")
        for r in records
    )
    for field in fields
}

total_cells = len(records) * len(fields)

overall_completeness = round(
    (total_cells - sum(missing_values.values()))
    / total_cells * 100,
    2
)

# Generate quality report
report = {
    "total_records": len(records),

    "total_fields": len(fields),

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

    "missing_values": missing_values,

    "overall_completeness": overall_completeness,

    "capacity_unit": "MW",

    "valid_capacity_records": len(records),

    "missing_capacity_records": 0,

    "non_imputed_capacity_records":
        len(records) - len(imputed_records),

    "imputed_capacity_records": len(imputed_records),

    "imputed_capacity_values": imputed_records,

    "capacity_note":
        "Imputed capacities are unverified and must "
        "be disclosed when used in analysis.",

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


# Save final dataset
temporary_output = OUTPUT.with_suffix(".tmp")

with temporary_output.open("w", encoding="utf-8") as f:

    for record in records:
        f.write(
            json.dumps(
                record,
                ensure_ascii=False,
                allow_nan=False
            ) + "\n"
        )

temporary_output.replace(OUTPUT)


# Save quality report
temporary_report = REPORT.with_suffix(".tmp")

with temporary_report.open("w", encoding="utf-8") as f:

    json.dump(
        report,
        f,
        indent=4,
        ensure_ascii=False
    )

temporary_report.replace(REPORT)


print("\n===== FINAL DATASET QUALITY REPORT =====")
print(json.dumps(report, indent=4, ensure_ascii=False))

print("\nFinal dataset:", OUTPUT)
print("Quality report:", REPORT)

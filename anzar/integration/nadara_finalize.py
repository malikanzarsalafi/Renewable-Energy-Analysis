import json
import re
import hashlib
from pathlib import Path
from collections import Counter

INPUT = Path("output/nadara_enriched.jsonl")
MANIFEST = Path("output/nadara_media_manifest.jsonl")
OUTPUT = Path("output/nadara_dataset.jsonl")
REPORT = Path("output/nadara_final_quality.json")

with INPUT.open(encoding="utf-8") as f:
    records = [json.loads(line) for line in f]

with MANIFEST.open(encoding="utf-8") as f:
    media = [json.loads(line) for line in f]

media_index = {
    item["original_url"]: item
    for item in media
}

assert len(media_index) == len(media)
assert len(records) == 257
assert len({
    r["source_project_id"] for r in records
}) == len(records)

status_mapping = {
    "Operational": "Operational",
    "Awaiting authorisation": "Planned",
    "Under construction": "Under Construction"
}

for record in records:

    # Standardize capacity
    original = record["capacity"]

    capacity = {
        "original": original,
        "mw": None,
        "value": None,
        "unit": None,
        "quality_flag": "missing"
    }

    if original:
        match = re.fullmatch(
            r"([\d,]+(?:\.\d+)?)\s*MW",
            original.strip()
        )

        if match:
            value = float(
                match.group(1).replace(",", "")
            )

            capacity["value"] = value
            capacity["unit"] = "MW"

            if record["source_project_id"] in {
                "2499", "2581"
            }:
                capacity["quality_flag"] = "mixed_capacity"
            else:
                capacity["mw"] = value
                capacity["quality_flag"] = "valid"
        else:
            capacity["quality_flag"] = "unresolved"

    record["capacity"] = capacity

    # Standardize status
    record["project_status"] = status_mapping.get(
        record["project_status"],
        record["project_status"]
    )

    # Integrate downloaded media
    integrated_images = []

    for url in record["images"]:

        item = media_index[url]

        assert item["download_status"] == "downloaded"

        path = Path(item["local_path"])

        assert path.is_file(), f"Missing file: {path}"

        checksum = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        assert checksum == item["sha256"], (
            f"Checksum mismatch: {path}"
        )

        integrated_images.append({
            key: value
            for key, value in item.items()
            if key != "download_status"
        })

    record["images"] = integrated_images

# Generate quality report
report = {
    "total_records": len(records),

    "missing_values": {
        field: sum(
            not r.get(field) for r in records
        )
        for field in [
            "project_name", "country", "company",
            "energy_type", "project_status", "images"
        ]
    },

    "countries": dict(Counter(
        r["country"] for r in records
    )),

    "companies": dict(Counter(
        r["company"] or "Unknown" for r in records
    )),

    "energy_types": dict(Counter(
        r["energy_type"] for r in records
    )),

    "project_statuses": dict(Counter(
        r["project_status"] for r in records
    )),

    "capacity_quality": dict(Counter(
        r["capacity"]["quality_flag"]
        for r in records
    )),

    "missing_normalized_mw": sum(
        r["capacity"]["mw"] is None
        for r in records
    ),

    "total_image_references": sum(
        len(r["images"]) for r in records
    ),

    "unique_images": len({
        img["image_id"]
        for r in records
        for img in r["images"]
    }),

    "duplicate_project_ids": len(records) - len({
        r["source_project_id"] for r in records
    })
}

report["missing_values"]["capacity"] = sum(
    r["capacity"]["original"] is None
    for r in records
)

# Save final dataset
temporary = OUTPUT.with_suffix(".tmp")

with temporary.open("w", encoding="utf-8") as f:
    for record in records:
        f.write(
            json.dumps(record, ensure_ascii=False) + "\n"
        )

temporary.replace(OUTPUT)

with REPORT.open("w", encoding="utf-8") as f:
    json.dump(
        report, f, indent=4, ensure_ascii=False
    )

print("\n===== FINAL QUALITY REPORT =====")
print(json.dumps(report, indent=4, ensure_ascii=False))

print("\nFinal dataset:", OUTPUT)
print("Quality report:", REPORT)

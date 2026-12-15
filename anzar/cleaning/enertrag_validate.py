import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

INPUT = Path("output/enertrag_cleaned.jsonl")
REPORT = Path("output/enertrag_final_quality.json")

with INPUT.open(encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

fields = [
    "project_name",
    "country",
    "company",
    "capacity",
    "energy_type",
    "project_status",
    "images",
    "source_url"
]

missing = {
    field: sum(not r.get(field) for r in records)
    for field in fields
}

names = Counter(
    (r["country"], r["project_name"].strip().casefold())
    for r in records
)

urls = Counter(r["source_url"] for r in records)

images = [
    url
    for r in records
    for url in r.get("images", [])
]

invalid_images = [
    url for url in images
    if urlparse(url).scheme not in ("http", "https")
    or not urlparse(url).netloc
]

report = {
    "total_records": len(records),
    "missing_values": missing,
    "countries": dict(Counter(r["country"] for r in records)),
    "companies": dict(Counter(r["company"] or "Unknown" for r in records)),
    "energy_types": dict(Counter(r["energy_type"] for r in records)),
    "project_statuses": dict(Counter(
        r["project_status"] or "Unknown" for r in records
    )),
    "capacity_quality": dict(Counter(
        r["capacity"]["quality_flag"] for r in records
    )),
    "missing_normalized_mw": sum(
        r["capacity"]["mw"] is None for r in records
    ),
    "duplicate_names": sum(n - 1 for n in names.values() if n > 1),
    "duplicate_source_urls": sum(n - 1 for n in urls.values() if n > 1),
    "total_image_references": len(images),
    "unique_images": len(set(images)),
    "invalid_image_urls": len(invalid_images)
}

with REPORT.open("w", encoding="utf-8") as f:
    json.dump(report, f, indent=4, ensure_ascii=False)

print("===== FINAL DATA QUALITY REPORT =====")
print(json.dumps(report, indent=4, ensure_ascii=False))
print("\nReport saved:", REPORT)

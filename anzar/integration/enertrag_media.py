import json
import hashlib
from pathlib import Path

INPUT = Path("output/enertrag_cleaned.jsonl")
OUTPUT = Path("output/enertrag_media_manifest.jsonl")

with INPUT.open(encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

manifest = {}

for record in records:
    for url in record["images"]:

        image_id = hashlib.sha256(
            url.encode("utf-8")
        ).hexdigest()[:20]

        if url not in manifest:
            manifest[url] = {
                "image_id": image_id,
                "original_url": url,
                "media_type": "image",
                "local_path": None,
                "download_status": "pending",
                "projects": []
            }

        manifest[url]["projects"].append({
            "project_name": record["project_name"],
            "country": record["country"],
            "source_url": record["source_url"]
        })

with OUTPUT.open("w", encoding="utf-8") as f:
    for item in manifest.values():
        f.write(json.dumps(item, ensure_ascii=False) + "\n")

print("===== MEDIA MANIFEST =====")
print("Total projects:", len(records))
print("Unique images:", len(manifest))
print("Image associations:", sum(
    len(item["projects"]) for item in manifest.values()
))
print("Manifest saved:", OUTPUT)

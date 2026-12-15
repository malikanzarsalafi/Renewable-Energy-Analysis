import json
import hashlib
from pathlib import Path

PROJECTS = Path("output/enertrag_cleaned.jsonl")
MEDIA = Path("output/enertrag_media_manifest.jsonl")
OUTPUT = Path("output/enertrag_dataset.jsonl")

def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

projects = read_jsonl(PROJECTS)
media = read_jsonl(MEDIA)

image_lookup = {
    item["original_url"]: item
    for item in media
}

assert len(image_lookup) == len(media), "Duplicate manifest URLs"

for item in media:
    assert item["download_status"] == "downloaded", item["original_url"]

    path = Path(item["local_path"])
    assert path.is_file(), f"Missing file: {path}"

    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    assert checksum == item["sha256"], f"Checksum mismatch: {path}"

total_images = 0

for project in projects:
    merged_images = []

    for url in project["images"]:
        image = image_lookup[url]

        merged_images.append({
            "image_id": image["image_id"],
            "original_url": image["original_url"],
            "file_name": image["file_name"],
            "local_path": image["local_path"],
            "media_type": image["media_type"],
            "format": image["format"],
            "width": image["width"],
            "height": image["height"],
            "file_size_bytes": image["file_size_bytes"],
            "sha256": image["sha256"]
        })

        total_images += 1

    project["images"] = merged_images

temporary = OUTPUT.with_suffix(".tmp")

with temporary.open("w", encoding="utf-8") as f:
    for project in projects:
        f.write(json.dumps(project, ensure_ascii=False) + "\n")

temporary.replace(OUTPUT)

print("===== FINAL MERGED DATASET =====")
print("Total projects:", len(projects))
print("Total image associations:", total_images)
print("Unique image files:", len(image_lookup))
print("Final dataset:", OUTPUT)
print("MERGE SUCCESSFUL")

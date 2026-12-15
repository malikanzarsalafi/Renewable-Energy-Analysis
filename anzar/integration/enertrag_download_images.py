import json
import time
import hashlib
import re
import requests

from pathlib import Path
from urllib.parse import urlparse
from PIL import Image
from collections import Counter

MANIFEST = Path("output/enertrag_media_manifest.jsonl")
MEDIA_DIR = Path("media/images/enertrag")
DELAY = 10
MAX_SIZE = 20 * 1024 * 1024

MEDIA_DIR.mkdir(parents=True, exist_ok=True)

with MANIFEST.open(encoding="utf-8") as f:
    records = [json.loads(line) for line in f if line.strip()]

session = requests.Session()
session.headers.update({
    "User-Agent": "UniversityRenewableEnergyResearch/1.0"
})

def save_manifest():
    temporary = MANIFEST.with_suffix(".tmp")

    with temporary.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    temporary.replace(MANIFEST)

def allowed(url):
    parsed = urlparse(url)

    if parsed.scheme != "https":
        return False

    if parsed.netloc != "enertrag.com":
        return False

    if parsed.path.startswith(("/admin/", "/_", "/content/download/")):
        return False

    if "=" in parsed.query:
        return False

    return True

formats = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
    "GIF": ".gif"
}

for index, record in enumerate(records, 1):

    url = record["original_url"]
    image_id = record["image_id"]

    print(f"\n[{index}/{len(records)}] {image_id}")

    existing = record.get("local_path")

    if record["download_status"] == "downloaded" and existing:
        try:
            with Image.open(existing) as img:
                img.verify()

            checksum = hashlib.sha256(
                Path(existing).read_bytes()
            ).hexdigest()

            if checksum == record.get("sha256"):
                print("Already downloaded and verified")
                continue

        except Exception:
            pass

    if not allowed(url):
        record["download_status"] = "blocked_by_policy"
        save_manifest()
        continue

    temporary = MEDIA_DIR / f"{image_id}.part"

    try:
        time.sleep(DELAY)

        with session.get(
            url,
            timeout=(10, 30),
            stream=True,
            allow_redirects=False
        ) as response:

            if response.status_code in (403, 429):
                record["download_status"] = "blocked"
                save_manifest()
                print("Access restricted. Stopping downloader.")
                break

            if response.status_code != 200:
                raise ValueError(f"HTTP {response.status_code}")

            content_type = response.headers.get("Content-Type", "")

            if not content_type.startswith("image/"):
                raise ValueError("Response is not an image")

            size = 0

            with temporary.open("wb") as f:
                for chunk in response.iter_content(8192):
                    size += len(chunk)

                    if size > MAX_SIZE:
                        raise ValueError("Image exceeds size limit")

                    f.write(chunk)

        with Image.open(temporary) as img:
            img.verify()

        with Image.open(temporary) as img:
            img.load()
            width, height = img.size
            image_format = img.format

        extension = formats.get(image_format)

        if not extension:
            raise ValueError("Unsupported image format")

        destination = MEDIA_DIR / f"{image_id}{extension}"

        temporary.replace(destination)

        record.update({
            "local_path": str(destination),
            "download_status": "downloaded",
            "file_name": destination.name,
            "file_size_bytes": destination.stat().st_size,
            "width": width,
            "height": height,
            "format": image_format,
            "sha256": hashlib.sha256(
                destination.read_bytes()
            ).hexdigest()
        })

        record.pop("error", None)

        print("Downloaded:", destination.name)
        print("Dimensions:", width, "x", height)

    except Exception as error:
        record["download_status"] = "failed"
        record["error"] = str(error)
        print("Failed:", error)

    finally:
        temporary.unlink(missing_ok=True)
        save_manifest()

print("\n===== DOWNLOAD SUMMARY =====")

for status, count in Counter(
    r["download_status"] for r in records
).items():
    print(f"{status}: {count}")

print("Manifest:", MANIFEST)
print("Media directory:", MEDIA_DIR)

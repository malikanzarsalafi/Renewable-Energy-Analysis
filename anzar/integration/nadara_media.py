import json
import time
import hashlib
import requests
from pathlib import Path
from urllib.parse import urlparse
from PIL import Image

INPUT = Path("output/nadara_enriched.jsonl")
OUTPUT = Path("output/nadara_media_manifest.jsonl")
MEDIA = Path("media/images/nadara")

DELAY = 10
MAX_SIZE = 20 * 1024 * 1024

MEDIA.mkdir(parents=True, exist_ok=True)

with INPUT.open(encoding="utf-8") as f:
    records = [json.loads(line) for line in f]

images = sorted({
    url
    for record in records
    for url in record["images"]
})

session = requests.Session()
session.headers["User-Agent"] = (
    "UniversityRenewableEnergyResearch/1.0"
)

manifest = []

for index, url in enumerate(images, 1):

    print(f"\n[{index}/{len(images)}] {url}")

    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.netloc != "nadara.com"
        or not parsed.path.startswith("/media/transforms/")
    ):
        print("Invalid image URL. Skipping.")
        continue

    image_id = hashlib.sha256(
        url.encode()
    ).hexdigest()[:20]

    temporary = MEDIA / f"{image_id}.part"

    time.sleep(DELAY)

    try:
        with session.get(
            url,
            timeout=60,
            stream=True,
            allow_redirects=False
        ) as response:

            if response.status_code in (403, 429):
                print("Access restricted. Stopping.")
                break

            response.raise_for_status()

            if response.status_code != 200:
                raise ValueError("Unexpected HTTP status")

            if not response.headers.get(
                "Content-Type", ""
            ).startswith("image/"):
                raise ValueError("Not an image")

            size = 0

            with temporary.open("wb") as f:
                for chunk in response.iter_content(8192):
                    size += len(chunk)

                    if size > MAX_SIZE:
                        raise ValueError("Image too large")

                    f.write(chunk)

        with Image.open(temporary) as img:
            img.verify()

        with Image.open(temporary) as img:
            img.load()
            width, height = img.size
            image_format = img.format

        extensions = {
            "JPEG": ".jpg",
            "PNG": ".png",
            "WEBP": ".webp"
        }

        if image_format not in extensions:
            raise ValueError("Unsupported image format")

        filename = image_id + extensions[image_format]
        destination = MEDIA / filename

        temporary.replace(destination)

        checksum = hashlib.sha256(
            destination.read_bytes()
        ).hexdigest()

        manifest.append({
            "image_id": image_id,
            "original_url": url,
            "file_name": filename,
            "local_path": str(destination),
            "media_type": "image",
            "format": image_format,
            "width": width,
            "height": height,
            "file_size_bytes": destination.stat().st_size,
            "sha256": checksum,
            "download_status": "downloaded"
        })

        print("Downloaded:", filename)
        print("Dimensions:", width, "x", height)

    except Exception as error:
        print("Failed:", error)
        temporary.unlink(missing_ok=True)

    with OUTPUT.open("w", encoding="utf-8") as f:
        for item in manifest:
            f.write(json.dumps(
                item, ensure_ascii=False
            ) + "\n")

print("\n===== MEDIA SUMMARY =====")
print("Expected images:", len(images))
print("Downloaded images:", len(manifest))
print("Missing images:", len(images) - len(manifest))
print("Media directory:", MEDIA)
print("Manifest:", OUTPUT)

import json
import time
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse
from collections import Counter
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

URL = "https://nadara.com/projects"
SELECTOR = "article[data-project-id]"
OUTPUT = Path("output/nadara_records.jsonl")
DELAY = 10
MAX_PAGES = 20

records = {}
visited = set()
completed = False

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    current_url = URL
    page_number = 1

    try:
        while current_url and page_number <= MAX_PAGES:

            if current_url in visited:
                print("Repeated page detected. Stopping.")
                break

            visited.add(current_url)

            print(f"\nCrawling page {page_number}: {current_url}")

            response = page.goto(
                current_url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            if response.status != 200:
                print("HTTP error:", response.status)
                break

            page.locator(SELECTOR).first.wait_for(
                state="visible",
                timeout=15000
            )

            soup = BeautifulSoup(page.content(), "html.parser")
            cards = soup.select(SELECTOR)

            if not cards:
                print("No project cards found.")
                break

            new_records = 0

            for card in cards:

                project_id = card["data-project-id"]

                if project_id in records:
                    continue

                heading = card.select_one("h3")

                if not heading:
                    continue

                tags = [
                    li.get_text(" ", strip=True)
                    for li in card.select(":scope > ul > li")
                ]

                capacity = None

                for metric in card.select("h4"):
                    label = metric.get_text(" ", strip=True)

                    if label.lower() == "installed capacity":
                        value = metric.parent.select_one("p")

                        if value:
                            capacity = value.get_text(
                                " ", strip=True
                            )
                        break

                detail_url = None

                for link in card.select("a[href]"):
                    candidate = urljoin(
                        current_url, link["href"]
                    )

                    parsed = urlparse(candidate)

                    if (
                        parsed.netloc == "nadara.com"
                        and parsed.path.startswith("/projects/")
                        and not re.fullmatch(
                            r"/projects/p\d+/?", parsed.path
                        )
                    ):
                        detail_url = candidate
                        break

                records[project_id] = {
                    "project_name": heading.get_text(
                        " ", strip=True
                    ),
                    "country": tags[0] if len(tags) == 3 else None,
                    "company": None,
                    "capacity": capacity,
                    "energy_type": tags[1] if len(tags) == 3 else None,
                    "project_status": tags[2] if len(tags) == 3 else None,
                    "images": [],
                    "source_project_id": project_id,
                    "source_url": detail_url or current_url,
                    "detail_url": detail_url
                }

                new_records += 1

            print("Projects on page:", len(cards))
            print("New records:", new_records)
            print("Total collected:", len(records))

            temporary = OUTPUT.with_suffix(".tmp")

            with temporary.open("w", encoding="utf-8") as f:
                for record in records.values():
                    f.write(
                        json.dumps(record, ensure_ascii=False)
                        + "\n"
                    )

            temporary.replace(OUTPUT)

            next_url = None

            for link in soup.select("a[href]"):
                if link.get_text(" ", strip=True).lower() == "next":
                    candidate = urljoin(
                        current_url, link["href"]
                    )

                    parsed = urlparse(candidate)

                    if (
                        parsed.scheme == "https"
                        and parsed.netloc == "nadara.com"
                        and re.fullmatch(
                            r"/projects/p\d+/?", parsed.path
                        )
                    ):
                        next_url = candidate
                        break

            if not next_url:
                completed = True
                break

            if new_records == 0:
                print("No new records. Stopping.")
                break

            current_url = next_url
            page_number += 1
            time.sleep(DELAY)

    finally:
        browser.close()

print("\n===== CRAWLING SUMMARY =====")
print("Reached last page:", completed)
print("Pages visited:", len(visited))
print("Total unique projects:", len(records))
print("Expected projects: 257")

print("\n===== COUNTRIES =====")
for name, count in Counter(
    r["country"] for r in records.values()
).most_common():
    print(name, ":", count)

print("\n===== ENERGY TYPES =====")
for name, count in Counter(
    r["energy_type"] for r in records.values()
).most_common():
    print(name, ":", count)

print("\n===== PROJECT STATUSES =====")
for name, count in Counter(
    r["project_status"] for r in records.values()
).most_common():
    print(name, ":", count)

print("\n===== MISSING VALUES =====")
for field in [
    "project_name", "country", "company",
    "capacity", "energy_type", "project_status", "images"
]:
    print(field, ":", sum(
        not r[field] for r in records.values()
    ))

print("\nProjects with detail pages:", sum(
    bool(r["detail_url"]) for r in records.values()
))

print("Output:", OUTPUT)

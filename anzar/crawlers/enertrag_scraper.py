import requests
import json
import re
import time
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
from datetime import datetime, timezone

BASE = "https://enertrag.com"
INPUT = Path("output/enertrag_urls.txt")
OUTPUT = Path("output/enertrag_records.jsonl")

DELAY = 10
LIMIT = 3

robots = RobotFileParser(BASE + "/robots.txt")
robots.read()

session = requests.Session()

def allowed(url):
    parsed = urlparse(url)

    return (
        parsed.hostname == "enertrag.com"
        and not parsed.query
        and robots.can_fetch("*", url)
    )


def normalize_capacity(value):

    if not value:
        return None

    match = re.fullmatch(
        r"(\d+(?:[.,]\d+)?)\s*(kW|MW|GW)",
        value.strip(),
        re.I
    )

    if not match:
        return None

    number = float(match.group(1).replace(",", "."))
    unit = match.group(2).lower()

    return number * {
        "kw": 0.001,
        "mw": 1,
        "gw": 1000
    }[unit]


def normalize_status(value):

    if not value:
        return None

    return {
        "in operation": "Operational",
        "operational": "Operational",
        "completed": "Completed",
        "planned": "Planned",
        "under construction": "Under Construction",
        "tba": None
    }.get(value.lower().strip(), value)


def get_field(lines, labels):

    for index, line in enumerate(lines[:-1]):

        label = line.lower().strip().rstrip(":")

        if label in labels:
            return lines[index + 1]

    return None


def scrape(url):

    if not allowed(url):
        return None

    time.sleep(DELAY)

    response = session.get(
        url,
        timeout=30,
        allow_redirects=False
    )

    if response.status_code in (403, 429):
        raise SystemExit("Access restricted. Stopping.")

    if response.status_code != 200:
        print("Skipped HTTP:", response.status_code)
        return None

    soup = BeautifulSoup(
        response.text, "html.parser"
    )

    main = soup.find("main") or soup.body
    heading = main.find("h1")

    if not heading:
        return None

    name = heading.get_text(" ", strip=True)

    # Isolate the actual project content.

    lines = main.get_text(
        "\n", strip=True
    ).splitlines()

    project_lines = []

    for line in lines:

        if line.strip() in [
            "Selected projects",
            "About ENERTRAG",
            "We are ENERTRAG",
            "News",
            "Contact"
        ]:
            break

        project_lines.append(line.strip())

    project_text = "\n".join(project_lines)

    capacity = get_field(
        project_lines,
        {"power class", "nominal power", "capacity"}
    )

    status = get_field(
        project_lines,
        {"status", "project status"}
    )

    location = get_field(
        project_lines,
        {"location", "country"}
    )

    # Find only the card linking to this project.

    card_data = {}

    for link in main.select("a[href]"):

        target = urljoin(BASE, link["href"])

        if target.rstrip("/") != url.rstrip("/"):
            continue

        for parent in link.parents:

            properties = parent.select(
                ".ce-project-card__property"
            )

            if not properties:
                continue

            if len(properties) > 4:
                break

            for prop in properties:

                spans = prop.find_all("span")

                if len(spans) >= 2:
                    card_data[
                        spans[0].get_text(strip=True)
                    ] = spans[1].get_text(strip=True)

            break

        if card_data:
            break

    capacity = capacity or card_data.get("Nominal Power")
    status = status or card_data.get("Status")
    location = location or card_data.get("Location")

    # Identify the energy category.

    energy_type = None

    categories = {
        "/hydrogen-projects/": "Hydrogen",
        "/photovoltaic-projects/": "Solar",
        "/wind-energy-projects/": "Wind",
        "/battery-storage-projects/": "Battery Storage"
    }

    for category, energy in categories.items():

        if category in url:
            energy_type = energy
            break

    # Identify explicitly mentioned countries.

    country = None

    countries = [
        "Germany", "France", "Vietnam",
        "Uruguay", "Poland", "Ghana",
        "Namibia", "South Africa"
    ]

    country_text = " ".join([
        name,
        location or "",
        project_text
    ])

    matches = [
        item for item in countries
        if re.search(
            r"\b" + re.escape(item) + r"\b",
            country_text,
            re.I
        )
    ]

    if len(matches) == 1:
        country = matches[0]

    # Company requires project-specific verification.

    company = None

    # Keep candidate project image references.
    # Do not download until reuse rights are checked.

    images = []

    for element in main.find_all(["h2", "img"]):

        if element.name == "h2":

            if element.get_text(" ", strip=True) in [
                "Selected projects",
                "About ENERTRAG",
                "We are ENERTRAG",
                "News",
                "Contact"
            ]:
                break

        if element.name == "img":

            src = element.get("src")

            if not src:
                continue

            image_url = urljoin(BASE, src)

            if allowed(image_url) and image_url not in images:
                images.append(image_url)

    return {
        "project_name": name,
        "country": country,
        "company": company,
        "capacity_mw": normalize_capacity(capacity),
        "energy_type": energy_type,
        "project_status": normalize_status(status),
        "images": images,
        "source_url": url,
        "collected_at": datetime.now(
            timezone.utc
        ).isoformat()
    }


urls = INPUT.read_text().splitlines()

# Test the three previously inspected projects first.

samples = [
    url for keyword in [
        "osterweddingen-hydrogen",
        "pv-field-kreuz",
        "wind-farm-dunowo"
    ]
    for url in urls
    if keyword in url
]

selected = samples if LIMIT == 3 else urls[:LIMIT]

count = 0

with OUTPUT.open("w", encoding="utf-8") as file:

    for url in selected:

        try:
            record = scrape(url)

            if record:

                file.write(
                    json.dumps(
                        record,
                        ensure_ascii=False
                    ) + "\n"
                )

                file.flush()

                count += 1

                print(json.dumps(
                    record,
                    indent=2,
                    ensure_ascii=False
                ))

        except requests.RequestException as error:
            print("Request failed:", error)

print("\n===== SCRAPING COMPLETE =====")
print("Records saved:", count)
print("Output:", OUTPUT)

import json
import time
import re
import requests
from pathlib import Path
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

BASE = "https://enertrag.com"

INPUT = Path("output/enertrag_final.jsonl")
OUTPUT = Path("output/enertrag_details.jsonl")

DELAY = 10

robots = RobotFileParser(BASE + "/robots.txt")
robots.read()

session = requests.Session()

records = [
    json.loads(line)
    for line in INPUT.read_text().splitlines()
    if line.strip()
]

keywords = re.compile(
    r"\b(wind|windpark|wind farm|wind power|"
    r"turbines?|solar|photovoltaic|pv|"
    r"hydrogen|electrolyser|electrolysis|"
    r"battery|storage|developer|developed|"
    r"operator|operated|owned|owner|"
    r"company|enertrag|germany|france|"
    r"poland|namibia|uruguay)\b",
    re.I
)


def allowed(url):

    parsed = urlparse(url)

    return (
        parsed.scheme == "https"
        and parsed.hostname == "enertrag.com"
        and not parsed.query
        and not parsed.path.startswith(
            ("/admin/", "/_", "/content/download/")
        )
        and robots.can_fetch("*", url)
    )


def inspect_project(record):

    url = record["source_url"]

    if not allowed(url):
        print("Access prohibited:", url)
        return None

    time.sleep(DELAY)

    response = session.get(
        url,
        timeout=30,
        allow_redirects=False
    )

    if response.status_code in (403, 429):
        raise SystemExit(
            "Access restricted. Stopping."
        )

    if response.status_code != 200:
        print("Skipped HTTP:", response.status_code)
        return None

    soup = BeautifulSoup(
        response.text, "html.parser"
    )

    main = soup.find("main")

    if not main:
        return None

    # Remove unrelated page components
    for element in main.select(
        "nav, footer, form, script, style, "
        "article.ce-project-card"
    ):
        element.decompose()

    evidence = []

    for element in main.find_all(
        ["h1", "h2", "h3", "p", "li", "tr"]
    ):

        text = element.get_text(" ", strip=True)

        if text.lower() in {
            "selected projects",
            "about enertrag",
            "we are enertrag",
            "more projects",
            "news",
            "contact"
        }:
            break

        if keywords.search(text):
            if text not in evidence:
                evidence.append(text)

    return {
        "project_name": record["project_name"],
        "source_url": url,
        "existing_country": record["country"],
        "existing_energy_type": record["energy_type"],
        "evidence": evidence
    }


completed = set()

if OUTPUT.exists():

    for line in OUTPUT.read_text().splitlines():

        if line.strip():
            completed.add(
                json.loads(line)["source_url"]
            )


with OUTPUT.open("a", encoding="utf-8") as file:

    for index, record in enumerate(records, 1):

        url = record["source_url"]

        if url in completed:
            continue

        print(
            f"[{index}/{len(records)}] "
            f"{record['project_name']}",
            flush=True
        )

        try:

            result = inspect_project(record)

            if result:

                file.write(
                    json.dumps(
                        result,
                        ensure_ascii=False
                    ) + "\n"
                )

                file.flush()

                print(
                    "Evidence found:",
                    len(result["evidence"]),
                    flush=True
                )

        except requests.RequestException as error:

            print("Request failed:", error)


print("\n===== DETAIL SCRAPING COMPLETE =====")
print("Output:", OUTPUT)

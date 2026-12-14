import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
from playwright.sync_api import sync_playwright

URL = "https://enertrag.com/projects-show-cases"
OUTPUT = Path("output/enertrag_cards.jsonl")
DELAY = 10

robots = RobotFileParser(
    "https://enertrag.com/robots.txt"
)
robots.read()

if not robots.can_fetch("*", URL):
    raise SystemExit("Access prohibited.")

time.sleep(DELAY)

records = {}

with sync_playwright() as p:

    browser = p.chromium.launch(headless=True)
    page = browser.new_page(
        viewport={"width": 1440, "height": 1000}
    )

    def guard(route):
        url = route.request.url

        if urlparse(url).hostname == "enertrag.com":
            if not robots.can_fetch("*", url):
                route.abort()
                return

        route.continue_()

    page.route("**/*", guard)

    response = page.goto(
        URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    if response.status != 200:
        browser.close()
        raise SystemExit("Website unavailable.")

    page.wait_for_timeout(DELAY * 1000)

    deny = page.get_by_role(
        "button", name="Deny", exact=True
    )

    if deny.count() and deny.first.is_visible():
        deny.first.click()

    for number in range(1, 13):

        if number > 1:

            button = page.locator(
                "button.pagination-page"
            ).filter(
                has_text=re.compile(f"^{number}$")
            )

            if button.count() != 1:
                print("Pagination unavailable:", number)
                break

            button.click(timeout=5000)
            page.wait_for_timeout(DELAY * 1000)

        cards = page.locator(
            "article.ce-project-card"
        )

        previous = len(records)

        for card in cards.all():

            link = card.locator(
                ".ce-project-card__title a"
            )

            if link.count() != 1:
                continue

            url = link.evaluate("el => el.href")

            if not robots.can_fetch("*", url):
                continue

            properties = {}

            for prop in card.locator(
                ".ce-project-card__property"
            ).all():

                spans = prop.locator("span")

                if spans.count() >= 2:
                    properties[
                        spans.nth(0).inner_text().strip()
                    ] = spans.nth(1).inner_text().strip()

            image = card.locator(
                ".ce-project-card__image img"
            )

            image_url = None

            if image.count():
                image_url = image.first.evaluate(
                    "el => el.src"
                )

            if image_url and not robots.can_fetch(
                "*", image_url
            ):
                image_url = None

            records[url] = {
                "project_name": link.inner_text().strip(),
                "location": properties.get("Location"),
                "capacity": properties.get("Nominal Power"),
                "project_status": properties.get("Status"),
                "images": [image_url] if image_url else [],
                "source_url": url
            }

        print(
            f"Page {number}: "
            f"{len(records) - previous} new records | "
            f"Total: {len(records)}"
        )

        with OUTPUT.open("w", encoding="utf-8") as file:
            for record in records.values():
                file.write(
                    json.dumps(
                        record, ensure_ascii=False
                    ) + "\n"
                )

    browser.close()

print("\n===== CARD SCRAPING COMPLETE =====")
print("Records:", len(records))
print("Saved to:", OUTPUT)

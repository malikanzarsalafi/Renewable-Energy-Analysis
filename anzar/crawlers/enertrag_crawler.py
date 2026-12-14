from playwright.sync_api import sync_playwright
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
from pathlib import Path
import time

URL = "https://enertrag.com/projects-show-cases"
OUTPUT = Path("output/enertrag_urls.txt")
DELAY = 10

robots = RobotFileParser()
robots.set_url("https://enertrag.com/robots.txt")
robots.read()

if not robots.can_fetch("*", URL):
    raise SystemExit("Crawling prohibited.")

time.sleep(DELAY)

discovered = set()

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
        raise SystemExit("Website unavailable.")

    page.wait_for_timeout(10000)

    deny = page.get_by_role(
        "button", name="Deny", exact=True
    )

    if deny.count() and deny.first.is_visible():
        deny.first.click()

    def discover():
        links = page.locator("a[href]").evaluate_all(
            "els => els.map(e => e.href)"
        )

        return {
            link.split("#")[0]
            for link in links
            if urlparse(link).hostname == "enertrag.com"
            and (
                "/projects-show-cases/featured-projects/" in link
                or "/projects-show-cases/more-projects-regional/" in link
            )
            and robots.can_fetch("*", link)
        }

    for number in range(1, 13):

        if number > 1:

            button = page.locator(
                "button.pagination-page"
            ).filter(
                has_text=f"^{number}$"
            )

            if button.count() != 1:
                button = page.get_by_role(
                    "button",
                    name=str(number),
                    exact=True
                )

            if button.count() != 1:
                print(f"Page {number} unavailable.")
                break

            try:
                button.click(timeout=5000)
                page.wait_for_timeout(DELAY * 1000)

            except Exception as error:
                print("Pagination stopped:", error)
                break

        links = discover()
        new_links = links - discovered

        discovered.update(links)

        print(
            f"Page {number}: "
            f"{len(new_links)} new URLs | "
            f"Total: {len(discovered)}"
        )

        OUTPUT.parent.mkdir(
            parents=True, exist_ok=True
        )

        OUTPUT.write_text(
            "\n".join(sorted(discovered)) + "\n",
            encoding="utf-8"
        )

    browser.close()

print("\n===== CRAWLING COMPLETE =====")
print("Unique project URLs:", len(discovered))
print("Saved to:", OUTPUT)

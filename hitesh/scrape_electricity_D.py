"""Scrape monthly electricity data (nrg_cb_em) from Eurostat and save as JSON."""

import calendar
import json
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright

COUNTRIES = {
    "DE": "Germany",
    "FR": "France",
    "PL": "Poland",
    "SE": "Sweden",
    "IT": "Italy",
    "ES": "Spain",
}

METRICS = {
    "AIM": "electricity_consumption",  # Available to internal market (GWh -> MWh)
    "IMP": "imports",                  # Electricity imports (GWh -> MWh)
    "EXP": "exports",                  # Electricity exports (GWh -> MWh)
}

START_MONTH = "2026-01"
OUTPUT_PATH = Path("data/electricity_consumption.json")

DATABROWSER_URL = (
    "https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_em/default/table?lang=en"
)
EUROSTAT_API_BASE = (
    "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nrg_cb_em"
)


def build_query_url() -> str:
    params = [
        ("format", "JSON"),
        ("lang", "EN"),
        ("freq", "M"),
        ("siec", "E7000"),
        ("unit", "GWH"),
        ("lastTimePeriod", "12"),
    ]
    for code in METRICS:
        params.append(("nrg_bal", code))
    for geo in COUNTRIES:
        params.append(("geo", geo))
    return f"{EUROSTAT_API_BASE}?{urlencode(params)}"


def parse_jsonstat(payload: dict) -> list[dict]:
    dim_ids = payload["id"]
    dim_sizes = payload["size"]
    dimensions = payload["dimension"]
    raw_values = payload.get("value", {})

    # Compute row-major strides for JSON-stat flat index lookup
    strides = [1] * len(dim_sizes)
    for idx in range(len(dim_sizes) - 2, -1, -1):
        strides[idx] = strides[idx + 1] * dim_sizes[idx + 1]

    cat_indices = {
        dim: dimensions[dim]["category"]["index"] for dim in dim_ids
    }

    def get_value(coords: dict[str, str]) -> float | None:
        flat_idx = 0
        for pos, dim in enumerate(dim_ids):
            flat_idx += cat_indices[dim][coords[dim]] * strides[pos]
        if isinstance(raw_values, dict):
            val = raw_values.get(str(flat_idx))
        elif isinstance(raw_values, list) and flat_idx < len(raw_values):
            val = raw_values[flat_idx]
        else:
            val = None
        return float(val) if val is not None else None

    periods = sorted(
        p for p in cat_indices["time"].keys() if p >= START_MONTH
    )

    records = []
    for geo_code, country_name in sorted(COUNTRIES.items(), key=lambda x: x[1]):
        for period in periods:
            extracted = {}
            for bal_code, field_name in METRICS.items():
                val_gwh = get_value(
                    {
                        "freq": "M",
                        "siec": "E7000",
                        "unit": "GWH",
                        "nrg_bal": bal_code,
                        "geo": geo_code,
                        "time": period,
                    }
                )
                if val_gwh is not None:
                    extracted[field_name] = round(val_gwh * 1000.0, 2)

            if len(extracted) < len(METRICS):
                continue

            year, month = map(int, period.split("-"))
            hours_in_month = calendar.monthrange(year, month)[1] * 24
            demand_mw = round(
                extracted["electricity_consumption"] / hours_in_month, 2
            )

            records.append(
                {
                    "country": country_name,
                    "month": period,
                    "electricity_consumption": extracted["electricity_consumption"],
                    "demand": demand_mw,
                    "imports": extracted["imports"],
                    "exports": extracted["exports"],
                }
            )

    return records


def scrape_electricity() -> list[dict]:
    api_url = build_query_url()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.goto(DATABROWSER_URL, wait_until="domcontentloaded", timeout=60000)

        response = context.request.get(api_url, timeout=60000)
        if not response.ok:
            browser.close()
            raise RuntimeError(
                f"Eurostat request failed with HTTP {response.status}"
            )

        payload = response.json()
        browser.close()

    return parse_jsonstat(payload)


def main() -> None:
    records = scrape_electricity()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
    print(f"Saved {len(records)} records to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()"""Scrape monthly electricity data (nrg_cb_em) from Eurostat and save as JSON."""

import calendar
import json
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright

COUNTRIES = {
    "DE": "Germany",
    "FR": "France",
    "PL": "Poland",
    "SE": "Sweden",
    "IT": "Italy",
    "ES": "Spain",
}

METRICS = {
    "AIM": "electricity_consumption",  # Available to internal market (GWh -> MWh)
    "IMP": "imports",                  # Electricity imports (GWh -> MWh)
    "EXP": "exports",                  # Electricity exports (GWh -> MWh)
}

START_MONTH = "2026-01"
OUTPUT_PATH = Path("data/electricity_consumption.json")

DATABROWSER_URL = (
    "https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_em/default/table?lang=en"
)
EUROSTAT_API_BASE = (
    "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nrg_cb_em"
)


def build_query_url() -> str:
    params = [
        ("format", "JSON"),
        ("lang", "EN"),
        ("freq", "M"),
        ("siec", "E7000"),
        ("unit", "GWH"),
        ("lastTimePeriod", "12"),
    ]
    for code in METRICS:
        params.append(("nrg_bal", code))
    for geo in COUNTRIES:
        params.append(("geo", geo))
    return f"{EUROSTAT_API_BASE}?{urlencode(params)}"


def parse_jsonstat(payload: dict) -> list[dict]:
    dim_ids = payload["id"]
    dim_sizes = payload["size"]
    dimensions = payload["dimension"]
    raw_values = payload.get("value", {})

    # Compute row-major strides for JSON-stat flat index lookup
    strides = [1] * len(dim_sizes)
    for idx in range(len(dim_sizes) - 2, -1, -1):
        strides[idx] = strides[idx + 1] * dim_sizes[idx + 1]

    cat_indices = {
        dim: dimensions[dim]["category"]["index"] for dim in dim_ids
    }

    def get_value(coords: dict[str, str]) -> float | None:
        flat_idx = 0
        for pos, dim in enumerate(dim_ids):
            flat_idx += cat_indices[dim][coords[dim]] * strides[pos]
        if isinstance(raw_values, dict):
            val = raw_values.get(str(flat_idx))
        elif isinstance(raw_values, list) and flat_idx < len(raw_values):
            val = raw_values[flat_idx]
        else:
            val = None
        return float(val) if val is not None else None

    periods = sorted(
        p for p in cat_indices["time"].keys() if p >= START_MONTH
    )

    records = []
    for geo_code, country_name in sorted(COUNTRIES.items(), key=lambda x: x[1]):
        for period in periods:
            extracted = {}
            for bal_code, field_name in METRICS.items():
                val_gwh = get_value(
                    {
                        "freq": "M",
                        "siec": "E7000",
                        "unit": "GWH",
                        "nrg_bal": bal_code,
                        "geo": geo_code,
                        "time": period,
                    }
                )
                if val_gwh is not None:
                    extracted[field_name] = round(val_gwh * 1000.0, 2)

            if len(extracted) < len(METRICS):
                continue

            year, month = map(int, period.split("-"))
            hours_in_month = calendar.monthrange(year, month)[1] * 24
            demand_mw = round(
                extracted["electricity_consumption"] / hours_in_month, 2
            )

            records.append(
                {
                    "country": country_name,
                    "month": period,
                    "electricity_consumption": extracted["electricity_consumption"],
                    "demand": demand_mw,
                    "imports": extracted["imports"],
                    "exports": extracted["exports"],
                }
            )

    return records


def scrape_electricity() -> list[dict]:
    api_url = build_query_url()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.goto(DATABROWSER_URL, wait_until="domcontentloaded", timeout=60000)

        response = context.request.get(api_url, timeout=60000)
        if not response.ok:
            browser.close()
            raise RuntimeError(
                f"Eurostat request failed with HTTP {response.status}"
            )

        payload = response.json()
        browser.close()

    return parse_jsonstat(payload)


def main() -> None:
    records = scrape_electricity()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
    print(f"Saved {len(records)} records to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

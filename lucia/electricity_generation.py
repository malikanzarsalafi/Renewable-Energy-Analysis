import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


class EnergyScraper:
    _base_url = "https://worldpowermonitor.com"
    _headers = {"User-Agent": "Data-engineering-project (educational use)"}
    _countries = None  # None = all European countries
    _start_year = 2020  # the site only publishes the last 24 months
    _end_year = 2026
    _output = Path("output/lucia")

    _energy_types = {
        "wind": "Wind",
        "solar": "Solar",
        "hydro": "Hydro",
        "bioenergy": "Bioenergy"
    }

    _energy_units = {"TWh": 1, "GWh": 0.001, "MWh": 0.000001}
    _capacity_units = {"TW": 1000, "GW": 1, "MW": 0.001}

    def __init__(self):
        self._records = []

    # ---------- Utilities ----------
    def request(self, url):
        time.sleep(1.5)
        response = requests.request("GET", url, headers=self._headers, timeout=60)
        print(f"\tGET {url} -> {response.status_code} {response.reason}")
        response.raise_for_status()
        return response

    def get_soup(self, url):
        return BeautifulSoup(self.request(url).content, "html.parser")

    def convert(self, text, units):
        """'132 TWh' -> 132.0 ; '70.0 GWh' -> 0.07 ; 'n/a' -> None"""
        match = re.match(r"([\d.,]+)\s*([A-Za-z]+)", text.strip())
        if not match or match.group(2) not in units:
            return None
        return round(float(match.group(1).replace(",", "")) * units[match.group(2)], 6)

    def read_tables(self, soup):
        """Returns every table as a list of dictionaries (header -> cell)."""
        for table in soup.find_all("table"):
            rows = [[c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
                    for tr in table.find_all("tr")]
            if len(rows) > 1:
                yield rows[0], [dict(zip(rows[0], cells)) for cells in rows[1:]]

    def monthly_values(self, soup, column):
        """{(year, month): TWh} from the table with 'Month' and the given column."""
        values = {}
        for header, rows in self.read_tables(soup):
            if "Month" not in header or column not in header:
                continue
            for row in rows:
                match = re.fullmatch(r"(\d{4})-(\d{2})", row.get("Month", ""))
                if not match:
                    continue
                year, month = int(match.group(1)), int(match.group(2))
                value = self.convert(row.get(column, ""), self._energy_units)
                if value is not None and self._start_year <= year <= self._end_year:
                    values[(year, month)] = value
        return values

    def annual_capacity(self, soup):
        """{year: GW} from the annual table. Capacity is not published monthly."""
        for header, rows in self.read_tables(soup):
            if "Year" in header and "Capacity" in header:
                return {int(r["Year"]): self.convert(r.get("Capacity", ""), self._capacity_units)
                        for r in rows if r.get("Year", "").isdigit()}
        return {}

    # ---------- 1. Countries ----------
    def search_countries(self):
        print("##### 1. REQUEST (list of countries) #####")
        url = self._base_url + "/europe/"
        soup = self.get_soup(url)
        countries = []
        for link in soup.select("table a[href]"):
            match = re.search(r"/countries/([a-z-]+)/$", urljoin(url, link["href"]))
            if match and match.group(1) not in countries:
                countries.append(match.group(1))
        return [c for c in countries if self._countries is None or c in self._countries]

    # ---------- 2. Monthly data ----------
    def get_generation(self):
        countries = self.search_countries()
        print("\n##### 2. REQUEST (monthly tables by country and energy type) #####")

        for country in countries:
            url = f"{self._base_url}/countries/{country}/"
            try:
                # total generation, needed to calculate the monthly share
                totals = self.monthly_values(self.get_soup(url), "Generation")
            except requests.RequestException as error:
                print("\tError:", error)
                totals = {}

            for code, name in self._energy_types.items():
                try:
                    soup = self.get_soup(f"{url}{code}/")
                except requests.RequestException as error:
                    print("\tError:", error)
                    continue
                self._records += self.build_records(soup, country, name, totals)

        print(f"\t{len(self._records)} records")

    def build_records(self, soup, country, energy_type, totals):
        generation = self.monthly_values(soup, energy_type)
        capacity = self.annual_capacity(soup)

        records = []
        years = sorted({year for year, month in generation})

        for year in years:
            months = [(year, month) for month in range(1, 13)]

            # Only aggregate complete calendar years
            if not all(key in generation for key in months):
                print(f"Skipping incomplete year: {country} {energy_type} {year}")
                continue

            annual_generation = sum(generation[key] for key in months)

            annual_total = None

            if all(key in totals for key in months):
                annual_total = sum(totals[key] for key in months)

            records.append({
                "country": country.replace("-", " ").title(),
                "year": year,
                "energy_type": energy_type,
                "installed_capacity_gw": capacity.get(year),
                "generation_twh": round(annual_generation, 6),
                "share_pct": round(
                    100 * annual_generation / annual_total, 2
                ) if annual_total and annual_total > 0 else None,
                "source": "worldpowermonitor"
            })

        return records

    # ---------- 3. Save data ----------
    def save_json(self):
        self._output.mkdir(parents=True, exist_ok=True)
        energy_types = [{"energy_type": name, "generation_unit": "TWh", "capacity_unit": "GW"}
                        for name in self._energy_types.values()]

        for filename, records in (("energy_generation.jsonl", self._records),
                                  ("energy_types.jsonl", energy_types)):
            with open(self._output / filename, "w", encoding="utf-8") as output_file:
                for record in records:
                    output_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(f"\t{self._output / filename}: {len(records)} rows")


if __name__ == "__main__":
    scraper = EnergyScraper()
    scraper.get_generation()
    print("\n##### 3. SAVING JSON #####")
    scraper.save_json()
    

import json
from pathlib import Path
from collections import Counter

INPUT = Path("output/enertrag_final.jsonl")
OUTPUT = Path("output/enertrag_validated.jsonl")
REPORT = Path("output/enertrag_quality_report.json")

# Energy types identified from collected evidence

WIND_PROJECTS = {
    "CHEMIN DE TULERAS",
    "Schönfeld project complex",
    "Mattheshöhe project complex",
    "Rosow community energy project",
    "SAINT-ANDRÉ-FARIVILLERS",
    "Dauer project complex",
    "CAMPREMY-BONVILLERS",
    "CHEMIN-BLANC",
    "DEMI-LIEUE",
    "ROINVILLE",
    "ORESMAUX",
    "FRESNOY-AU-VAL",
    "BOUGAINVILLE",
    "CAIX",
    "LIANCOURT",
    "REMIGNY-LY-FONTAINE",
    "LA BRIE CHAMPENOISE",
    "ANGUILCOURT",
    "SISSY-MÉZIERES",
    "SOUTH TERNOIS",
    "EAST TERNOIS",
    "CROISETTE I",
    "CROISETTE II",
    "LA VILLE-AUX-BOIS-LÈS-DIZY",
    "TERNOIS NORTH",
    "BOIS GUILLAUME"
}

# Companies explicitly associated with projects
# through development, planning or operation

COMPANIES = {
    "PV field Kreuz Uckermark":
        "ENERTRAG",

    "Hyphen: Project for green hydrogen in Namibia":
        "Hyphen Hydrogen Energy",

    "Wind farm Dunowo, Poland":
        "ENERTRAG",

    "Brandenburg eSAF":
        "ENERTRAG; Zaffra",

    "Green Fuels Lausitz":
        "Hamburger Rieger GmbH; ENERTRAG",

    "Windpark Wiesenau":
        "ENERTRAG",

    "Lübs-Ferdinandshof wind project":
        "ENERTRAG",

    "Penkun wind project":
        "ENERTRAG",

    "Lüssow-Schmatzin wind project":
        "ENERTRAG; wpd; naturwind",

    "Schönfeld project complex":
        "Bürgerwind Schönfeld UG & Co KG",

    "Mattheshöhe project complex":
        "Bürgerwind Matteshöhe UG & Co. KG; "
        "Bürgerwind Koppelsee UG & Co KG",

    "Ramin wind project":
        "ENERTRAG",

    "Rosow community energy project":
        "ENERTRAG Windfeld Schönfeld III GmbH & Co KG",

    "Dauer project complex":
        "ENERTRAG",

    "Kassow wind project":
        "ENERTRAG",

    "Ramelsloh wind project":
        "ENERTRAG",

    "Iserlohn wind project":
        "ENERTRAG",

    "Nordkirchen wind project":
        "ENERTRAG",

    "Tambor: E-methanol from green hydrogen":
        "ENERTRAG",

    "BOIS GUILLAUME":
        "ENERTRAG",

    "Bonnhagen wind project I":
        "ENERTRAG",

    "Reference power plant Lausitz":
        "Energiequelle; ENERTRAG; "
        "Zweckverband Industriepark Schwarze Pumpe"
}

records = []
issues = []

for line in INPUT.read_text().splitlines():

    if not line.strip():
        continue

    record = json.loads(line)
    name = record["project_name"]

    # Resolve missing country

    if name == "Dauer project complex":
        record["country"] = "Germany"

    # Resolve missing energy types

    if not record["energy_type"]:

        if name in WIND_PROJECTS:
            record["energy_type"] = "Wind"

        elif name == "Aube PV":
            record["energy_type"] = "Solar"

            issues.append({
                "project": name,
                "field": "energy_type",
                "note": "Inferred from project name"
            })

    # Assign companies from reviewed evidence

    if name in COMPANIES:
        record["company"] = COMPANIES[name]

    # Preserve conflicting capacity information

    if name == "Wind farm Dunowo, Poland":

        issues.append({
            "project": name,
            "field": "capacity",
            "listing_mw": 186,
            "detail_mw": 218.4,
            "note": "Conflicting source values"
        })

        record["capacity"]["mw"] = None

    # Record missing fields

    for field in [
        "country",
        "company",
        "energy_type",
        "project_status"
    ]:

        if not record.get(field):

            issues.append({
                "project": name,
                "field": field,
                "note": "Not verified"
            })

    records.append(record)


# Verify unique records

urls = {r["source_url"] for r in records}

assert len(records) == 70, "Unexpected record count"
assert len(urls) == 70, "Duplicate URLs detected"


# Save validated records

with OUTPUT.open("w", encoding="utf-8") as file:

    for record in records:

        file.write(
            json.dumps(
                record,
                ensure_ascii=False
            ) + "\n"
        )


# Save data quality report

REPORT.write_text(
    json.dumps(
        issues,
        indent=2,
        ensure_ascii=False
    ),
    encoding="utf-8"
)


print("\n===== FINAL DATASET SUMMARY =====")
print("Total records:", len(records))
print("Unique URLs:", len(urls))

print("\n===== COUNTRIES =====")

for value, count in Counter(
    r["country"] for r in records
).items():
    print(value, ":", count)

print("\n===== ENERGY TYPES =====")

for value, count in Counter(
    r["energy_type"] for r in records
).items():
    print(value, ":", count)

print("\n===== FIELD COMPLETENESS =====")

for field in [
    "project_name",
    "country",
    "company",
    "energy_type",
    "project_status",
    "images"
]:

    available = sum(
        bool(r.get(field)) for r in records
    )

    print(f"{field}: {available}/70")

print("\n===== UNRESOLVED ENERGY TYPES =====")

for record in records:

    if not record["energy_type"]:
        print(record["project_name"])

print("\nDataset:", OUTPUT)
print("Quality report:", REPORT)

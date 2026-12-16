import csv
from pathlib import Path
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
OUTPUT = ROOT / "visualizations"

OUTPUT.mkdir(parents=True, exist_ok=True)

plt.style.use("seaborn-v0_8-whitegrid")

GREEN = "#16866B"
BLUE = "#2563A6"
ORANGE = "#E69F32"


def read(query):
    with (RESULTS / f"{query}.csv").open(
        encoding="utf-8-sig"
    ) as file:
        return list(csv.DictReader(file))


def save(fig, query):
    fig.tight_layout()
    path = OUTPUT / f"{query}.png"
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("Saved:", path)


def chart(query, title, draw):

    rows = read(query)

    fig, ax = plt.subplots(
        figsize=(11, min(18, max(6, len(rows) * 0.26)))
    )

    ax.set_title(title, fontsize=16, fontweight="bold", pad=20)

    if not rows:
        ax.text(
            0.5, 0.5,
            "No data available for the selected query period",
            ha="center",
            va="center",
            transform=ax.transAxes,
            fontsize=13
        )
        ax.set_axis_off()
    else:
        draw(ax, rows)

    save(fig, query)


# Q1: Projects by country

def q1(ax, rows):
    rows = sorted(
        rows, key=lambda r: int(r["total_projects"])
    )

    ax.barh(
        [r["country_name"] for r in rows],
        [int(r["total_projects"]) for r in rows],
        color=GREEN
    )

    ax.set_xlabel("Number of projects")


# Q2: Operational projects by energy type

def q2(ax, rows):

    rows = sorted(
        rows, key=lambda r: int(r["operational_projects"])
    )

    ax.barh(
        [r["energy_type"] for r in rows],
        [int(r["operational_projects"]) for r in rows],
        color=BLUE
    )

    ax.set_xlabel("Operational projects")


# Q3: Renewable generation by country and technology

def q3(ax, rows):

    countries = sorted({r["country_name"] for r in rows})
    technologies = sorted({r["energy_type"] for r in rows})

    values = defaultdict(float)

    for r in rows:
        key = (r["country_name"], r["energy_type"])
        values[key] += float(r["generation_twh"])

    bottom = [0.0] * len(countries)

    for technology in technologies:

        generation = [
            values[(c, technology)] for c in countries
        ]

        ax.barh(
            countries, generation,
            left=bottom, label=technology
        )

        bottom = [
            a + b for a, b in zip(bottom, generation)
        ]

    ax.set_xlabel("Electricity generation (TWh)")
    ax.legend()


# Q4: Electricity price trends

def q4(ax, rows):

    groups = defaultdict(list)

    for r in rows:
        if r["currency"] == "EUR" and r["average_price"]:
            groups[r["country_name"]].append(
                (int(r["year"]), float(r["average_price"]))
            )

    for country, values in groups.items():

        values.sort()

        ax.plot(
            [x[0] for x in values],
            [x[1] for x in values],
            marker="o",
            label=country
        )

    ax.set_xticks(
        sorted({x[0] for values in groups.values() for x in values})
    )

    ax.set_xlabel("Year")
    ax.set_ylabel("Average electricity price (EUR/MWh)")

    if groups:
        ax.legend(ncol=2, fontsize=8)


# Q5: Generation versus consumption

def q5(ax, rows):

    y = list(range(len(rows)))

    ax.barh(
        [v - 0.18 for v in y],
        [float(r["generation_twh"]) for r in rows],
        height=0.35,
        label="Generation",
        color=GREEN
    )

    ax.barh(
        [v + 0.18 for v in y],
        [float(r["consumption_twh"]) for r in rows],
        height=0.35,
        label="Available for final consumption",
        color=BLUE
    )

    ax.set_yticks(y)
    ax.set_yticklabels([r["country_name"] for r in rows])
    ax.set_xlabel("Electricity (TWh)")
    ax.invert_yaxis()
    ax.legend()


# Q6: Renewable generation versus electricity prices

def q6(ax, rows):

    for r in rows:

        if r["currency"] != "EUR":
            continue

        x = float(r["renewable_generation_twh"])
        y = float(r["average_electricity_price"])

        ax.scatter(x, y, color=GREEN, s=60)
        ax.annotate(
            r["country_name"], (x, y),
            xytext=(5, 5),
            textcoords="offset points",
            fontsize=8
        )

    ax.set_xlabel("Renewable generation (TWh)")
    ax.set_ylabel("Electricity price (EUR/MWh)")


# Q7: Media references by source

def q7(ax, rows):

    x = list(range(len(rows)))

    ax.bar(
        [v - 0.18 for v in x],
        [int(r["media_references"]) for r in rows],
        width=0.35,
        label="Media references",
        color=GREEN
    )

    ax.bar(
        [v + 0.18 for v in x],
        [int(r["unique_media_files"]) for r in rows],
        width=0.35,
        label="Unique media files",
        color=BLUE
    )

    ax.set_xticks(x)
    ax.set_xticklabels([r["source_name"] for r in rows])
    ax.set_ylabel("Number of media items")
    ax.legend()


chart("Q1", "Renewable Energy Projects by Country", q1)
chart("Q2", "Operational Projects by Energy Type", q2)
chart("Q3", "Renewable Electricity Generation", q3)
chart("Q4", "European Electricity Price Trends", q4)
chart("Q5", "Electricity Generation vs Consumption", q5)
chart("Q6", "Renewable Generation vs Electricity Prices", q6)
chart("Q7", "Media Collection by Data Source", q7)

print("\n===== VISUALIZATIONS GENERATED =====")
print("Output directory:", OUTPUT)

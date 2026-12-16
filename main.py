import argparse
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent


PIPELINE = {

    "crawl": [
        ("anzar", "crawlers/enertrag_crawler.py"),
        ("anzar", "crawlers/enertrag_cards.py"),
        ("anzar", "integration/enertrag_enrich.py"),
        ("anzar", "crawlers/enertrag_details.py"),
        ("anzar", "crawlers/nadara_crawler.py"),
        ("lucia", "electricity_generation.py"),
        ("utkarsh", "Electricity_Generated.py"),
        ("utkarsh", "Electricity_consumed.py"),
        ("utkarsh", "Electricity_prices.py"),
    ],

    "clean": [
        ("anzar", "integration/enertrag_finalize.py"),
        ("anzar", "cleaning/enertrag_clean.py"),
        ("anzar", "cleaning/enertrag_validate.py"),
        ("anzar", "cleaning/nadara_clean.py"),
        ("anzar", "integration/nadara_enrich.py"),
    ],

    "media": [
        ("anzar", "integration/enertrag_media.py"),
        ("anzar", "integration/enertrag_download_images.py"),
        ("anzar", "integration/enertrag_merge_media.py"),
        ("anzar", "integration/nadara_media.py"),
        ("anzar", "integration/nadara_finalize.py"),
    ],

    "merge": [
        ("anzar", "integration/merge_projects.py"),
    ],

    "upload": [
        ("anzar", "integration/upload_projects.sh"),
        (".", "upload_team.py"),
    ],

    "init": [
        ("sql", "init_database.py"),
    ],

    "ingest": [
        ("anzar", "integration/ingest_mysql.py"),
        ("lucia", "integration/ingest_mysql.py"),
        ("utkarsh", "integration/ingest_mysql.py"),
    ],

    "analysis": [
        ("sql", "run_analysis.py"),
    ],
}


def run_script(member, script, execute, environment):

    working_directory = ROOT / member
    script_path = working_directory / script

    if not script_path.is_file():
        raise FileNotFoundError(script_path)

    if script_path.suffix == ".py":

        command = [
            sys.executable,
            "-u",
            str(script_path)
        ]

    elif script_path.suffix == ".sh":

        command = [
            "bash",
            str(script_path)
        ]

    else:

        raise ValueError(f"Unsupported script: {script}")

    print(f"\nMember: {member.capitalize()}")
    print(f"Script: {script}", flush=True)

    if not execute:

        print("Status: READY (dry run)")
        return

    started = time.time()

    subprocess.run(
        command,
        cwd=working_directory,
        env=environment,
        check=True,
    )

    elapsed = time.time() - started

    print(f"Status: SUCCESS ({elapsed:.2f} seconds)")


def main():

    parser = argparse.ArgumentParser(
        description="Renewable Energy Analysis Pipeline"
    )

    parser.add_argument(
        "--stage",
        choices=[
            "all",
            "local",
            "crawl",
            "clean",
            "media",
            "merge",
            "upload",
            "init",
            "database",
            "ingest",
            "analysis",
        ],
        default="all",
    )

    parser.add_argument(
        "--execute",
        action="store_true",
    )

    parser.add_argument(
        "--allow-upload",
        action="store_true",
    )

    parser.add_argument(
        "--allow-ingest",
        action="store_true",
    )

    parser.add_argument(
        "--database",
        default="renewable_energy_pipeline_test",
    )

    args = parser.parse_args()

    if args.stage == "all":

        stages = list(PIPELINE.keys())

    elif args.stage == "database":

        stages = ["init", "ingest", "analysis"]

    elif args.stage == "local":

        stages = ["crawl", "clean", "media", "merge"]

    else:

        stages = [args.stage]

    if args.execute and "upload" in stages:
        if not args.allow_upload:
            parser.error("HDFS upload requires --allow-upload")

    if args.execute and "ingest" in stages:

        if not args.allow_ingest:
            parser.error("Ingestion requires --allow-ingest")

        if not args.database.startswith(
            "renewable_energy_pipeline_"
        ):
            parser.error(
                "For safety, automated ingestion currently "
                "supports testing databases only."
            )

    environment = os.environ.copy()


    hdfs_root = environment.get(
        "RENEWABLE_HDFS_ROOT", "/project"
    ).rstrip("/")

    if (
        hdfs_root != "/project"
        and not hdfs_root.startswith("/project/")
    ) or ".." in hdfs_root.split("/"):
        parser.error("Invalid HDFS root")

    environment["RENEWABLE_HDFS_ROOT"] = hdfs_root
    environment["HDFS_BASE"] = hdfs_root + "/anzar"

    environment["UPLOAD_MEDIA"] = "yes"
    environment["RENEWABLE_DB"] = args.database

    print("=" * 60)
    print("RENEWABLE ENERGY ANALYSIS")
    print("CENTRAL TEAM PIPELINE")
    print("=" * 60)

    print(
        "Mode:",
        "EXECUTION" if args.execute else "DRY RUN"
    )

    print("Database:", args.database)
    print("Stages:", ", ".join(stages))

    print(
        "Team extraction and ingestion: "
        "Anzar, Lucia and Utkarsh"
    )

    started = time.time()

    try:

        for stage in stages:

            for member, script in PIPELINE[stage]:

                if not (ROOT / member / script).is_file():

                    raise FileNotFoundError(
                        ROOT / member / script
                    )

        for stage in stages:

            print("\n" + "=" * 60)
            print("STAGE:", stage.upper())
            print("=" * 60)

            for member, script in PIPELINE[stage]:

                run_script(
                    member,
                    script,
                    args.execute,
                    environment,
                )

    except (
        subprocess.CalledProcessError,
        FileNotFoundError,
        ValueError,
    ) as error:

        print("\n===== PIPELINE FAILED =====")
        print(error)

        sys.exit(1)

    except KeyboardInterrupt:

        print("\nPipeline interrupted.")

        sys.exit(130)

    print("\n" + "=" * 60)

    if args.execute:

        print("PIPELINE EXECUTION COMPLETE")

    else:

        print("PIPELINE DRY RUN COMPLETE")
        print("No scripts were executed.")

    print(
        f"Total time: {time.time() - started:.2f} seconds"
    )

    print("=" * 60)


if __name__ == "__main__":
    main()

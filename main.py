import argparse
import getpass
from datetime import datetime
from uuid import uuid4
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
        ("sql", "generate_visualizations.py"),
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
        env={
            key: value
            for key, value in environment.items()
            if key != "RENEWABLE_MYSQL_PASSWORD"
            or script in [
                "integration/ingest_mysql.py",
                "init_database.py",
                "run_analysis.py"
            ]
        },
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
        default=None,
    )


    parser.add_argument(
        "--member",
        choices=["anzar", "lucia", "utkarsh", "hitesh"]
    )

    parser.add_argument("--hadoop-container")
    parser.add_argument("--hdfs-root")

    args = parser.parse_args()

    member = args.member or "anzar"

    needs_hdfs = args.stage in [
        "all", "upload", "database", "ingest"
    ]

    needs_mysql = args.stage in [
        "all", "init", "database", "ingest", "analysis"
    ]

    if args.execute and needs_hdfs and not args.member:
        member = input(
            "Your name (anzar/lucia/utkarsh/hitesh): "
        ).strip().lower()

        if member not in ["anzar", "lucia", "utkarsh", "hitesh"]:
            parser.error("Invalid team member")

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id += "_" + uuid4().hex[:6]

    if args.database is None:
        if args.stage in ["all", "database", "init"]:
            args.database = (
                f"renewable_energy_pipeline_{member}_{run_id}"
            )
        else:
            args.database = "renewable_energy_pipeline_test"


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

    if args.hdfs_root:
        environment["RENEWABLE_HDFS_ROOT"] = args.hdfs_root

    elif args.stage in ["all", "upload"]:
        if not environment.get("RENEWABLE_HDFS_ROOT"):
            environment["RENEWABLE_HDFS_ROOT"] = (
                f"/project/pipeline-tests/{member}_{run_id}"
            )

    if args.execute and needs_hdfs:

        default_container = (
            "hadoop-master" if member == "anzar"
            else f"hadoop-worker-{member}"
        )

        container = args.hadoop_container or input(
            f"Hadoop container [{default_container}]: "
        ).strip() or default_container

        environment["HADOOP_CONTAINER"] = container

        try:
            subprocess.run(
                ["sudo", "docker", "exec", container,
                 "hdfs", "dfs", "-ls", "/project"],
                check=True
            )
        except subprocess.CalledProcessError:
            parser.error("Cannot access shared HDFS")

    environment.pop("RENEWABLE_MYSQL_PASSWORD", None)

    if args.execute and needs_mysql:

        environment["MYSQL_HOST"] = input(
            "MySQL host [127.0.0.1]: "
        ).strip() or "127.0.0.1"

        environment["MYSQL_PORT"] = input(
            "MySQL port [3306]: "
        ).strip() or "3306"

        environment["MYSQL_USER"] = input(
            "MySQL username [root]: "
        ).strip() or "root"

        environment["RENEWABLE_MYSQL_PASSWORD"] = (
            getpass.getpass("MySQL password: ")
        )

        import mysql.connector

        try:
            connection = mysql.connector.connect(
                host=environment["MYSQL_HOST"],
                port=int(environment["MYSQL_PORT"]),
                user=environment["MYSQL_USER"],
                password=environment["RENEWABLE_MYSQL_PASSWORD"]
            )
            connection.close()
            print("MySQL connection successful.")

        except Exception as error:
            parser.error(f"MySQL connection failed: {error}")

    print("Pipeline operator:", member)
    print("HDFS root:", environment.get(
        "RENEWABLE_HDFS_ROOT", "/project"
    ))
    print("Target database:", args.database)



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

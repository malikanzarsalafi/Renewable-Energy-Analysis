#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$(realpath "${BASH_SOURCE[0]}")")/.."

CONTAINER="${HADOOP_CONTAINER:-hadoop-master}"

HDFS_BASE="${HDFS_BASE:-/project/anzar}"

DATASET="output/energy_projects.jsonl"

QUALITY_REPORT="output/energy_projects_quality.json"


hdfs() {

    sudo docker exec "$CONTAINER" hdfs dfs "$@"

}


upload_file() {

    local source="$1"
    local destination="$2"

    echo "Uploading: $source"

    sudo docker exec -i "$CONTAINER" \
        hdfs dfs -put -f - "$destination" < "$source"

}


echo "===== STARTING HDFS UPLOAD ====="

echo "Destination: $HDFS_BASE"

[[ -s "$DATASET" ]]
[[ -s "$QUALITY_REPORT" ]]

if [[ "${UPLOAD_MEDIA:-no}" == "yes" ]]; then

    [[ -d "media/images/enertrag" ]]
    [[ -d "media/images/nadara" ]]

fi


# Create HDFS directories

hdfs -mkdir -p \
    "$HDFS_BASE/processed" \
    "$HDFS_BASE/media/images/enertrag" \
    "$HDFS_BASE/media/images/nadara"


# Upload final processed dataset

upload_file \
    "$DATASET" \
    "$HDFS_BASE/processed/energy_projects.jsonl"


# Upload data quality report

upload_file \
    "$QUALITY_REPORT" \
    "$HDFS_BASE/processed/energy_projects_quality.json"


# Upload physical media

if [[ "${UPLOAD_MEDIA:-no}" == "yes" ]]; then

    for website in enertrag nadara; do

        while IFS= read -r -d '' image; do

            filename=$(basename "$image")

            upload_file \
                "$image" \
                "$HDFS_BASE/media/images/$website/$filename"

        done < <(
            find "media/images/$website" \
                -type f \
                ! -name '.gitkeep' \
                -print0
        )

    done

fi


# Verify dataset integrity

LOCAL_HASH=$(sha256sum "$DATASET" | awk '{print $1}')

HDFS_HASH=$(
    hdfs -cat "$HDFS_BASE/processed/energy_projects.jsonl" |
    sha256sum | awk '{print $1}'
)

if [[ "$LOCAL_HASH" != "$HDFS_HASH" ]]; then

    echo "ERROR: Dataset checksum mismatch"

    exit 1

fi


echo "===== VERIFYING HDFS STORAGE ====="

hdfs -ls "$HDFS_BASE/processed"

hdfs -count "$HDFS_BASE/media/images/enertrag"

hdfs -count "$HDFS_BASE/media/images/nadara"

echo "Local checksum: $LOCAL_HASH"
echo "HDFS checksum:  $HDFS_HASH"

echo "Dataset integrity: VERIFIED"

echo "===== UPLOAD COMPLETE ====="

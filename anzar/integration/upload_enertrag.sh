#!/bin/bash

set -euo pipefail

cd "$(dirname "$(realpath "${BASH_SOURCE[0]}")")/.."

CONTAINER="hadoop-master"
HDFS_BASE="/project/raw/anzar/records"

FILES=(
    "enertrag_validated.jsonl"
    "enertrag_quality_report.json"
)

echo "===== UPLOADING TO HDFS ====="

for FILE in "${FILES[@]}"; do

    sudo docker cp \
        "output/$FILE" \
        "$CONTAINER:/tmp/$FILE"

    sudo docker exec "$CONTAINER" \
        hdfs dfs -put -f \
        "/tmp/$FILE" "$HDFS_BASE/"

    sudo docker exec "$CONTAINER" \
        rm -f "/tmp/$FILE"

    echo "Uploaded: $FILE"

done

echo "===== HDFS FILES ====="

sudo docker exec "$CONTAINER" \
    hdfs dfs -ls "$HDFS_BASE"

echo "===== RECORD COUNT ====="

sudo docker exec "$CONTAINER" \
    hdfs dfs -cat \
    "$HDFS_BASE/enertrag_validated.jsonl" | wc -l

echo "===== UPLOAD COMPLETE ====="

#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$(realpath "${BASH_SOURCE[0]}")")/.."

CONTAINER="hadoop-master"
HDFS_BASE="/project/anzar"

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

# Create required directories
hdfs -mkdir -p \
    "$HDFS_BASE/processed" \
    "$HDFS_BASE/media/images/enertrag" \
    "$HDFS_BASE/media/images/nadara"

# Upload combined dataset
upload_file \
    "output/energy_projects.jsonl" \
    "$HDFS_BASE/processed/energy_projects.jsonl"

# Upload images
if [[ "${UPLOAD_MEDIA:-no}" == "yes" ]]; then

    for website in enertrag nadara; do

        while IFS= read -r -d '' image; do

            filename=$(basename "$image")

            upload_file "$image" \
                "$HDFS_BASE/media/images/$website/$filename"

        done < <(
            find "media/images/$website" \
                -type f \
                ! -name '.gitkeep' \
                -print0
        )

    done

fi

echo "===== VERIFYING HDFS STORAGE ====="

hdfs -ls "$HDFS_BASE/processed"

hdfs -count "$HDFS_BASE/media/images/enertrag"
hdfs -count "$HDFS_BASE/media/images/nadara"

hdfs -du -h "$HDFS_BASE"

echo "===== UPLOAD COMPLETE ====="

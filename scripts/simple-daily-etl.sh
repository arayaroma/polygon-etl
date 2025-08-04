#!/bin/bash

# Simple Daily ETL Script for Polygon Data
# This script runs the ETL pipeline for the previous business day

set -e  # Exit on error

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Load environment variables from .env file
if [ -f "$PROJECT_DIR/.env" ]; then
    export $(grep -v '^#' "$PROJECT_DIR/.env" | xargs)
fi

# Calculate previous business day
get_previous_business_day() {
    local day_of_week=$(date +%u)  # 1=Monday, 7=Sunday
    
    case $day_of_week in
        1)  # Monday - get Friday's data (3 days ago)
            date -d "3 days ago" +%Y-%m-%d
            ;;
        *)  # Other days - get previous day
            date -d "1 day ago" +%Y-%m-%d
            ;;
    esac
}

# Get target date (use parameter or calculate previous business day)
TARGET_DATE="${1:-$(get_previous_business_day)}"

echo "$(date): Starting ETL pipeline for $TARGET_DATE"

# Run the ETL pipeline using the CLI
cd "$PROJECT_DIR"

python3 -m polygon_etl.cli pipeline \
    --start-date "$TARGET_DATE" \
    --end-date "$TARGET_DATE" \
    --schema "${POSTGRES_SCHEMA:-public}" \
    --table "${ETL_TABLE:-day_aggregates}" \
    --workers "${ETL_WORKERS:-4}"

echo "$(date): ETL pipeline completed for $TARGET_DATE"

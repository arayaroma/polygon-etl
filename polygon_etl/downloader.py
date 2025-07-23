#!/usr/bin/env python3
"""
Download Polygon minute‑aggregate flat‑files into a local staging tree.

Examples
--------
# Dry‑run: list keys for one week of July 2025
polygon-etl download --start-date 2025-07-14 --end-date 2025-07-18 --dry-run

# Download, using 6 concurrent threads
polygon-etl download --start-date 2025-07-14 --end-date 2025-07-18 --workers 6
"""
import os
import sys
import datetime as dt
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import boto3
from boto3.s3.transfer import TransferConfig
import logging

logger = logging.getLogger(__name__)

ENDPOINT = "https://files.polygon.io"
BUCKET = "flatfiles"
PREFIX_FMT = "us_stocks_sip/minute_aggs_v1/{y}/{m:02d}/{y}-{m:02d}-{d:02d}.csv.gz"


def s3_client():
    """Create S3 client with Polygon credentials"""
    key = os.getenv("POLYGON_S3_ACCESS_KEY")
    secret = os.getenv("POLYGON_S3_SECRET_KEY")
    if not (key and secret):
        raise ValueError("Export POLYGON_S3_ACCESS_KEY and POLYGON_S3_SECRET_KEY first.")
    return boto3.client(
        "s3",
        aws_access_key_id=key,
        aws_secret_access_key=secret,
        endpoint_url=ENDPOINT,
    )


def daterange(start, end):
    """Generate date range from start to end (inclusive)"""
    day = dt.timedelta(days=1)
    while start <= end:
        yield start
        start += day


def download_one(client, key, dest):
    """Download a single file from S3"""
    local = Path(dest) / key
    local.parent.mkdir(parents=True, exist_ok=True)
    cfg = TransferConfig(max_concurrency=4)  # threads for one big file
    client.download_file(BUCKET, key, str(local), Config=cfg)
    return key


def main(args):
    """Main downloader function"""
    if not hasattr(args, "start_date") or not args.start_date:
        raise ValueError("--start-date is required")
    if not hasattr(args, "end_date") or not args.end_date:
        raise ValueError("--end-date is required")

    start = dt.date.fromisoformat(args.start_date)
    end = dt.date.fromisoformat(args.end_date)
    dest = getattr(args, "dest", "data/raw")
    workers = getattr(args, "workers", 4)
    dry_run = getattr(args, "dry_run", False)

    keys = [PREFIX_FMT.format(y=d.year, m=d.month, d=d.day) for d in daterange(start, end)]

    if dry_run:
        logger.info("Dry run - files that would be downloaded:")
        for key in keys:
            print(key)
        return

    logger.info(f"Downloading {len(keys)} files with {workers} workers to {dest}")

    s3 = s3_client()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        tasks = {pool.submit(download_one, s3, k, dest): k for k in keys}
        for t in as_completed(tasks):
            logger.info(f"✔ Downloaded: {tasks[t]}")


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--start-date", required=True, help="YYYY‑MM‑DD")
    p.add_argument("--end-date", required=True, help="YYYY‑MM‑DD")
    p.add_argument("--dest", default="data/raw")
    p.add_argument("--workers", type=int, default=4, help="Parallel download threads")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    main(args)

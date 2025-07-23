#!/usr/bin/env python3
"""
Parallel stream loader for Polygon minute/day aggregate CSV.gz files into
PostgreSQL raw.aggregates.

Usage examples
--------------
Load an entire directory with 2 workers (good for a 2‑vCPU VM):
    python polygon_loader_parallel.py --data-path data/raw --workers 2

Load a single file:
    python polygon_loader_parallel.py --file-path data/raw/2020/01/2020-01-02.csv.gz

Environment variables (required unless PG_DSN is supplied):
    PGHOST, PGUSER, PGPASSWORD, PGDATABASE

Optionally, you can set a full connection string via PG_DSN instead, e.g.:
    export PG_DSN="host=localhost user=myuser password=secret dbname=market"

The script keeps RAM usage tiny because each worker streams rows directly from
`gzip.open(..., "rt")` into a `COPY` command.  It commits once per file, so
failures are isolated and restartable.
"""
import gzip
import logging
import os
import pathlib
from concurrent.futures import ProcessPoolExecutor, as_completed

import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv

# -----------------------------------------------------------------------------
# Configuration & globals
# -----------------------------------------------------------------------------
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(processName)s %(message)s",
)
logger = logging.getLogger(__name__)

COPY_CMD = sql.SQL(
    """
    COPY raw.aggregates
          (ticker, volume, open, close, high, low,
           window_start_ns, transactions)
    FROM STDIN WITH (FORMAT csv, HEADER true)
"""
)

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------


def make_conn():
    """Return a new psycopg2 connection using env vars or PG_DSN."""
    dsn = os.getenv("PG_DSN")
    if dsn:
        return psycopg2.connect(dsn)

    required = ["PGHOST", "PGUSER", "PGPASSWORD", "PGDATABASE"]
    missing = [v for v in required if not os.getenv(v)]
    if missing:
        raise ConnectionError(
            "Missing required env vars: " + ", ".join(missing) + ".  Set them or provide PG_DSN."
        )
    return psycopg2.connect()


def load_file(path_str: str):
    """Worker function: stream one GZ file into Postgres and return its path."""
    path = pathlib.Path(path_str)
    conn = make_conn()
    cur = conn.cursor()
    try:
        with gzip.open(path, "rt") as fh:
            cur.copy_expert(COPY_CMD, fh)

        cur.execute(
            """
            UPDATE raw.aggregates
               SET file_name = %s,
                    data_loaded_at = now()
             WHERE file_name IS NULL
            """,
            (str(path),),
        )
        conn.commit()
        logger.info("\u2714 Loaded %s", path)
    except Exception as e:
        conn.rollback()
        logger.error("\u26a0 Error loading %s: %s", path, e)
        raise
    finally:
        cur.close()
        conn.close()
    return path_str


def ingest_directory(data_path: str, workers: int):
    """Fan‑out loader: distribute files across worker processes."""
    files = sorted(pathlib.Path(data_path).rglob("*.csv.gz"))
    if not files:
        logger.warning("No *.csv.gz files found under %s", data_path)
        return

    logger.info("Found %d files, loading with %d workers ...", len(files), workers)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(load_file, str(p)): p for p in files}
        for fut in as_completed(futs):
            # Exceptions propagate here; letting them raise will cancel remaining tasks.
            fut.result()


# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------


def main(args):
    if args.file_path:
        load_file(args.file_path)
    else:
        ingest_directory(args.data_path, getattr(args, "workers", 2))


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--data-path", default="data", help="Path to data directory")
    p.add_argument("--file-path", help="Load single file instead of directory")
    p.add_argument(
        "--workers",
        type=int,
        default=2,
        help="Number of parallel worker processes (default: CPU count)",
    )
    args = p.parse_args()
    main(args)

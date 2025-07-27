import os, io, gzip, csv, pathlib, time, psycopg2
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from psycopg2 import sql
from polygon_etl.utils.logger import logger
from polygon_etl.utils.interfaces import AbstractLoader, LoaderParams


COPY_CMD_TEMPLATE = """
COPY {schema}.{table}
      (ticker, volume, open, close, high, low,
       window_start_ns, transactions, file_name, data_loaded_at)
FROM STDIN WITH (FORMAT csv, HEADER true)
"""

# -----------------------------------------------------------------------------
# Target tickers
# -----------------------------------------------------------------------------
# TODO: Should be configurable via CLI, like
#       --target-tickers GSIW,HCTI,IXHL,ORIS,RAYA,AIRE,SOND,BLMZ,VOLT,PXLW
#
TARGET_TICKERS = {
    "GSIW",  # Garden Stage Ltd. (Yahoo Finance)
    "HCTI",  # Healthcare Triangle Inc. (Polygon)
    "IXHL",  # Incannex Healthcare Inc. (Yahoo Finance)
    "ORIS",  # Oriental Rise Holdings Ltd. (StockAnalysis)
    "RAYA",  # Erayak Power Solution Group (Yahoo Finance)
    "AIRE",  # reAlpha Tech Corp. (Yahoo Finance)
    "SOND",  # Sonder Holdings Inc. (Yahoo Finance)
    "BLMZ",  # BloomZ Inc. (Yahoo Finance)
    "VOLT",  # Valens Semiconductor Ltd. (Yahoo Finance)
    "PXLW",  # Pixelworks Inc.
}


class PostgresLoader(AbstractLoader):
    """
    PostgresLoader is responsible for loading CSV data into a PostgreSQL database table.
    It supports reading gzip-compressed CSV files, appending metadata columns, and bulk loading
    the data using PostgreSQL's COPY command. Database connection parameters are sourced from
    environment variables, and the loader logs key events and errors during the process.
    """

    def __init__(self, schema: str, table: str):
        """
        Initialize a PostgresLoader instance.

        Args:
            schema (str): The name of the PostgreSQL schema where the table resides.
            table (str): The name of the PostgreSQL table to load data into.
        """
        self.schema = schema
        self.table = table
        self.timezone = "America/Costa_Rica"
        self.logger = logger.bind(component="loader")

    def make_conn(self):
        load_dotenv()
        dsn = os.getenv("PG_DSN")

        if dsn:
            return psycopg2.connect(dsn)

        required = ["PGHOST", "PGUSER", "PGPASSWORD", "PGDATABASE"]
        missing = [v for v in required if not os.getenv(v)]

        if missing:
            self.logger.error(
                event="loader.missing_env_vars",
                missing=missing,
                message="Missing required environment variables for Postgres connection.",
            )
            raise RuntimeError(f"Missing env vars: {missing}")

        return psycopg2.connect()

    def get_processed_files(self) -> set[str]:
        conn = self.make_conn()
        cur = conn.cursor()
        query = sql.SQL("SELECT DISTINCT file_name FROM {}.{} WHERE file_name IS NOT NULL").format(
            sql.Identifier(self.schema), sql.Identifier(self.table)
        )
        try:
            cur.execute(query)
            files = {row[0] for row in cur.fetchall()}
            self.logger.info(
                event="loader.processed_files.found",
                schema=self.schema,
                table=self.table,
                count=len(files),
            )
            return files
        except Exception as e:
            self.logger.warning(
                event="loader.processed_files.error",
                schema=self.schema,
                table=self.table,
                error=str(e),
            )
            return set()
        finally:
            cur.close()
            conn.close()

    def load(self, file_path: str, params: LoaderParams) -> int:
        start = time.time()
        path = pathlib.Path(file_path)
        self.logger.info(
            event="loader.load.start", path=str(path), schema=self.schema, table=self.table
        )

        conn = self.make_conn()
        cur = conn.cursor()
        q = sql.SQL("SELECT 1 FROM {}.{} WHERE file_name=%s LIMIT 1").format(
            sql.Identifier(self.schema), sql.Identifier(self.table)
        )

        try:
            cur.execute(q, (str(path),))
            if cur.fetchone():
                self.logger.info(event="loader.load.skip", path=str(path))
                return 0
        except Exception as e:
            self.logger.warning(event="loader.load.read.error", path=str(path), error=str(e))
        finally:
            cur.close()
            conn.close()

        buf = io.StringIO()
        rows_written = 0
        with gzip.open(path, "rt") as fh:
            reader = csv.reader(fh)
            writer = csv.writer(buf)
            header = next(reader)
            header.extend(["file_name", "data_loaded_at"])
            writer.writerow(header)
            now_iso = datetime.now(ZoneInfo(self.timezone)).isoformat(timespec="microseconds")
            for row in reader:
                # if row[0] not in TARGET_TICKERS:
                #     continue
                row.extend([str(path), now_iso])
                writer.writerow(row)
                rows_written += 1
        buf.seek(0)

        conn = self.make_conn()
        cur = conn.cursor()

        try:
            copy_cmd = sql.SQL(COPY_CMD_TEMPLATE).format(
                schema=sql.Identifier(self.schema), table=sql.Identifier(self.table)
            )
            cur.copy_expert(copy_cmd, buf)
            conn.commit()

            dur_ms = int((time.time() - start) * 1000)
            self.logger.info(
                event="loader.load.success", path=file_path, duration_ms=dur_ms, rows=rows_written
            )
            return rows_written
        except Exception as e:
            conn.rollback()
            self.logger.error(event="loader.load.error", path=file_path, error=str(e))
            raise
        finally:
            cur.close()
            conn.close()

    def ingest_directory(
        self, data_path: str, workers: int, force: bool = False, executor_cls=None
    ):
        """Ingest all csv.gz files in the specified directory"""
        import concurrent.futures

        start = time.time()
        files = sorted(pathlib.Path(data_path).rglob("*.csv.gz"))
        self.logger.info(
            event="loader.ingest_directory.discover", data_path=data_path, count=len(files)
        )

        processed = set() if force else self.get_processed_files()
        to_proc = [f for f in files if str(f) not in processed]
        self.logger.info(
            event="loader.ingest_directory.plan",
            total=len(files),
            new=len(to_proc),
            skipped=len(files) - len(to_proc),
        )

        if not to_proc:
            return

        if executor_cls is None:
            executor_cls = concurrent.futures.ProcessPoolExecutor

        with executor_cls(max_workers=workers) as pool:
            for fut in concurrent.futures.as_completed(
                {
                    pool.submit(
                        self.load, str(f), LoaderParams(schema=self.schema, table=self.table)
                    ): f
                    for f in to_proc
                }
            ):
                try:
                    fut.result()
                except Exception:
                    self.logger.exception(
                        event="loader.ingest_directory.error",
                        message="Error processing file",
                    )

        total = time.time() - start
        avg = total / len(to_proc)
        self.logger.info(
            event="loader.ingest_directory.success",
            processed=len(to_proc),
            total_time=total,
            avg_time=avg,
        )

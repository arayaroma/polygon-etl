import os, datetime as dt, boto3, contextvars
from concurrent.futures import ThreadPoolExecutor, as_completed
from boto3.s3.transfer import TransferConfig
from pathlib import Path
from typing import Iterator, Union
from botocore.client import BaseClient
from botocore.exceptions import ClientError
from dotenv import load_dotenv
from structlog.contextvars import bind_contextvars, get_contextvars

from polygon_etl.utils.logger import logger
from polygon_etl.utils.interfaces import AbstractExtractor, ExtractorParams
from polygon_etl.utils.decorators.retry_decorator import retry_backoff


class PolygonExtractor(AbstractExtractor):
    BUCKET = "flatfiles"
    ENDPOINT = "https://files.polygon.io"
    PREFIXES = {
        "minute": "us_stocks_sip/minute_aggs_v1/{y}/{m:02d}/{y}-{m:02d}-{d:02d}.csv.gz",
        "daily": "us_stocks_sip/day_aggs_v1/{y}/{m:02d}/{y}-{m:02d}-{d:02d}.csv.gz",
    }

    def __init__(self, workers=4, s3_client=None):
        self.workers = workers
        self.logger = logger.bind(component="extractor")
        self._s3_client = s3_client

    def s3_client(self):
        load_dotenv()
        key = os.getenv("POLYGON_S3_ACCESS_KEY")
        secret = os.getenv("POLYGON_S3_SECRET_KEY")

        if not (key and secret):
            raise ValueError("Export POLYGON_S3_ACCESS_KEY and POLYGON_S3_SECRET_KEY first.")
        return boto3.client(
            "s3",
            aws_access_key_id=key,
            aws_secret_access_key=secret,
            endpoint_url=self.ENDPOINT,
        )

    def daterange(self, start, end):
        day = dt.timedelta(days=1)
        while start <= end:
            yield start
            start += day

    @retry_backoff(max_retries=3, base_delay=1.0, max_delay=10.0)
    def extract_one(self, client: BaseClient, key: str, dest: Union[str, Path]) -> str:
        local = Path(dest) / key
        local.parent.mkdir(parents=True, exist_ok=True)
        cfg = TransferConfig(max_concurrency=4)
        try:
            client.download_file(self.BUCKET, key, str(local), Config=cfg)
            self.logger.info(event="extractor.download.success", key=key, path=str(local))
            return key
        except ClientError as e:
            status_code = int(e.response["Error"]["Code"])
            if status_code == 404:
                self.logger.warning(
                    event="extractor.download.file_not_found",
                    key=key,
                    status_code=status_code,
                    message=f"File not found: {key}",
                )
                return ""
            self.logger.error(
                event="extractor.download.error",
                key=key,
                status_code=status_code,
                message=f"Error extracting {key}: {e}",
            )
            return ""
        except Exception as e:
            self.logger.error(
                event="extractor.download.unexpected_error",
                key=key,
                message=str(e),
            )
            return ""

    def extract(self, params: ExtractorParams) -> Iterator[tuple[str, Path]]:

        # build S3 keys
        prefix = self.PREFIXES[params.granularity]
        keys = [
            prefix.format(y=d.year, m=d.month, d=d.day)
            for d in self.daterange(params.start_date, params.end_date)
        ]

        if params.dry_run:
            self.logger.info(event="extractor.dry_run", total=len(keys))
            for k in keys:
                print(k)
            return iter([])

        # announce start & propagate ctx to workers
        self.logger.info(
            event="extractor.start",
            total_files=len(keys),
            workers=self.workers,
        )
        bind_contextvars(
            trace_id=get_contextvars().get("trace_id"),
            run_id=get_contextvars().get("run_id"),
        )

        s3 = self.s3_client()
        results = []

        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {
                pool.submit(contextvars.copy_context().run, self.extract_one, s3, k, params.dest): k
                for k in keys
                if params.force or not (Path(params.dest) / k).exists()
            }

            for fut in as_completed(futures):
                k = futures[fut]
                downloaded = fut.result()
                if downloaded:
                    p = Path(params.dest) / downloaded
                    results.append((downloaded, p))

        return iter(results)

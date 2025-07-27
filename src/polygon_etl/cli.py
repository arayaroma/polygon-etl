import pathlib, argparse, sys, uuid
from datetime import date
from structlog.contextvars import bind_contextvars
from polygon_etl.utils.interfaces import ExtractorParams, LoaderParams
from polygon_etl.utils.logger import logger
from polygon_etl.loaders.factory import get_loader
from polygon_etl.extractors.factory import get_extractor
from polygon_etl.utils.decorators.etl_decorator import etl_command
from polygon_etl.pipeline import ETLPipeline


@etl_command("extract", component="extractor")
def _extractor_main(args):
    try:
        start_dt: date = date.fromisoformat(args.start_date)
        end_dt: date = date.fromisoformat(args.end_date)
    except ValueError as exc:
        logger.error(
            event="extract.failure", error=str(exc), message="Invalid date format. Use YYYY-MM-DD."
        )
        sys.exit(1)

    if start_dt > end_dt:
        logger.error(
            event="extract.failure",
            error="Invalid date range",
            message="--start-date must be on or before --end-date.",
        )
        sys.exit(1)

    params = ExtractorParams(
        start_date=start_dt,
        end_date=end_dt,
        dest=pathlib.Path(args.dest),
        granularity=args.granularity,
        dry_run=args.dry_run,
        force=args.force,
        workers=args.workers,
    )

    extractor = get_extractor(name="polygon", params=params)

    count = 0
    for key, path in extractor.extract(params):
        logger.debug(event="extract.file", key=key, path=str(path))
        count += 1

    return {"count": count}


@etl_command("load", component="loader")
def _loader_main(args):
    if not args.schema or not args.table:
        logger.error(event="load.failure", error="--schema and --table are required.")
        sys.exit(1)

    params = LoaderParams(
        schema=args.schema,
        table=args.table,
    )

    loader = get_loader(name="postgres", params=params)

    if args.file_path:
        loader.load(file_path=args.file_path, params=params)
        return {"count": 1}
    else:
        count = loader.ingest_directory(
            data_path=args.data_path,
            workers=args.workers,
            force=args.force,
        )

        return {"count": count}


def download_command(args):
    _extractor_main(args)


def load_command(args):
    _loader_main(args)


def pipeline_command(args):
    try:
        start_dt = date.fromisoformat(args.start_date)
        end_dt = date.fromisoformat(args.end_date)
    except Exception as exc:
        logger.error(
            event="pipeline.failure",
            error=str(exc),
            message="Invalid date format. Use YYYY-MM-DD.",
        )
        sys.exit(1)

    if start_dt > end_dt:
        logger.error(
            event="pipeline.failure",
            error="Invalid date range",
            message="--start-date must be on or before --end-date.",
        )
        sys.exit(1)

    extract_params = ExtractorParams(
        start_date=start_dt,
        end_date=end_dt,
        dest=pathlib.Path(getattr(args, "dest", "data/raw")),
        granularity=getattr(args, "granularity", "daily"),
        dry_run=getattr(args, "dry_run", False),
        force=getattr(args, "force", False),
        workers=getattr(args, "workers", 4),
    )

    schema = getattr(args, "schema", None)
    table = getattr(args, "table", None)

    if not schema or not table:
        logger.error(event="pipeline.failure", message="--schema and --table are required.")
        sys.exit(1)
    load_params = LoaderParams(
        schema=schema,
        table=table,
    )

    run_id = uuid.uuid4().hex
    trace_id = run_id

    ctx = logger.bind(service="polygon-etl", component="cli", run_id=run_id, trace_id=trace_id)

    bind_contextvars(trace_id=trace_id, run_id=run_id)

    pipeline = ETLPipeline(extract_params, load_params, trace_id=trace_id)

    files = pipeline.run()

    ctx.info(event="pipeline.success", files=files, message=f"Loaded {files} files")


def create_parser():
    parser = argparse.ArgumentParser(
        description="Polygon ETL – Extract, Transform, Load utility for Polygon API data"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Download subcommand
    dp = subparsers.add_parser("download", help="Download data from Polygon.io")
    dp.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    dp.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    dp.add_argument("--dest", default="data/raw", help="Destination directory")
    dp.add_argument("--workers", type=int, default=4, help="Parallel download threads")
    dp.add_argument("--dry-run", action="store_true", help="List files without downloading")
    dp.add_argument(
        "--granularity",
        choices=["minute", "daily"],
        default="daily",
        help="Data granularity to download",
    )
    dp.add_argument("--force", action="store_true", help="Redownload even if exists")
    dp.set_defaults(func=download_command)

    # Load subcommand
    lp = subparsers.add_parser("load", help="Load data into PostgreSQL")
    lp.add_argument("--file-path", help="Path to a single CSV.gz file to load")
    lp.add_argument("--data-path", default="data", help="Directory to scan for CSV.gz files")
    lp.add_argument("--workers", type=int, default=4, help="Parallel worker processes")
    lp.add_argument("--schema", required=True, help="Target PostgreSQL schema")
    lp.add_argument(
        "--table",
        required=True,
        choices=["day_aggregates", "minute_aggregates"],
        help="Target PostgreSQL table",
    )
    lp.add_argument("--force", action="store_true", help="Ignore already processed files")
    lp.set_defaults(func=load_command)

    # Pipeline subcommand
    pp = subparsers.add_parser("pipeline", help="Run the ETL pipeline")
    pp.add_argument("--start-date", required=True, help="Start date (YYYY-MM-DD)")
    pp.add_argument("--end-date", required=True, help="End date (YYYY-MM-DD)")
    pp.add_argument("--dest", default="data/raw", help="Destination directory")
    pp.add_argument("--workers", type=int, default=4, help="Parallel worker processes")
    pp.add_argument("--dry-run", action="store_true", help="List files without downloading")
    pp.add_argument(
        "--granularity",
        choices=["minute", "daily"],
        default="daily",
        help="Data granularity to download",
    )
    pp.add_argument("--force", action="store_true", help="Redownload even if exists")
    pp.add_argument("--schema", required=True, help="Target PostgreSQL schema")
    pp.add_argument(
        "--table",
        required=True,
        choices=["day_aggregates", "minute_aggregates"],
        help="Target PostgreSQL table",
    )
    pp.set_defaults(func=pipeline_command)

    return parser


def main(argv=None):
    """Entry point exposed for console script"""
    parser = create_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()

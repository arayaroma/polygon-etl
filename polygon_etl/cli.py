#!/usr/bin/env python3
"""
CLI interface for Polygon ETL
"""

import argparse
import sys
from datetime import datetime, date
import logging


def setup_logging(verbose: bool = False):
    """Setup logging configuration"""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def download_command(args):
    """Handle download command"""
    from .downloader import main as download_main

    download_main(args)


def load_command(args):
    """Handle load command"""
    from .loader import main as load_main

    load_main(args)


def create_parser():
    """Create argument parser"""
    parser = argparse.ArgumentParser(
        description="Polygon ETL - Extract, Transform, Load utility for Polygon API data"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Download subcommand
    download_parser = subparsers.add_parser("download", help="Download data from Polygon API")
    download_parser.add_argument(
        "--start-date", required=True, type=str, help="Start date (YYYY-MM-DD format)"
    )
    download_parser.add_argument(
        "--end-date", required=True, type=str, help="End date (YYYY-MM-DD format)"
    )
    download_parser.add_argument(
        "--dest", default="data/raw", help="Destination directory (default: data/raw)"
    )
    download_parser.add_argument(
        "--workers", type=int, default=4, help="Number of parallel download threads (default: 4)"
    )
    download_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="List files that would be downloaded without downloading",
    )
    download_parser.set_defaults(func=download_command)

    # Load subcommand
    load_parser = subparsers.add_parser("load", help="Load data to PostgreSQL")
    load_parser.add_argument("--file-path", type=str, help="Path to specific CSV.gz file to load")
    load_parser.add_argument(
        "--data-path",
        default="data",
        help="Path to data directory to scan for CSV.gz files (default: data)",
    )
    load_parser.set_defaults(func=load_command)

    return parser


def main():
    """Main CLI entry point"""
    parser = create_parser()
    args = parser.parse_args()

    setup_logging(args.verbose)

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\nOperation cancelled by user")
        sys.exit(1)
    except Exception as e:
        logging.error(f"Error: {e}")
        if args.verbose:
            logging.exception("Full traceback:")
        sys.exit(1)


if __name__ == "__main__":
    main()

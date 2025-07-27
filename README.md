# Polygon ETL

<!-- Test Status Badge -->

[![Tests Status](badges/tests-badge.svg)](https://github.com/smallcaps-quant/polygon-etl/actions/workflows/test.yml)

<!-- Coverage Badge -->

[![Coverage Status](badges/coverage-badge.svg)](https://github.com/smallcaps-quant/polygon-etl/blob/main/reports/coverage/html/index.html)

## Description

Polygon ETL is a utility for Extract, Transform, and Load (ETL) of financial data from Polygon.io, supporting both flat files and REST APIs. It automates the data flow from download to loading into PostgreSQL databases.

## Main Components

- **Extractors:** Download Polygon data (minute/day aggregates) from S3.
- **Loaders:** Load extracted data into a PostgreSQL database.
- **Pipeline:** Orchestrates the complete ETL process.
- **Decorators:** Add features like retries and structured logging.
- **CLI:** Command-line interface to run the ETL.

## Supported APIs

### Flat Files APIs

- [Minute Aggregates](https://polygon.io/docs/flat-files/stocks/minute-aggregates)
- [Day Aggregates](https://polygon.io/docs/flat-files/stocks/day-aggregates)

### REST APIs

- [Short Interest](https://polygon.io/docs/rest/stocks/fundamentals/short-interest)
- [Short Volume](https://polygon.io/docs/rest/stocks/fundamentals/short-volume)

## Quick Usage

```bash
etl extract --start-date YYYY-MM-DD --end-date YYYY-MM-DD --dest ./data/raw --granularity daily
etl load --schema public --table stocks --timezone UTC
```

## Requirements

- Python >= 3.7
- PostgreSQL
- Environment variables for Polygon S3 credentials

## Project Structure

- `src/polygon_etl/extractors/`: Data extraction logic
- `src/polygon_etl/loaders/`: Database loading logic
- `src/polygon_etl/pipeline.py`: ETL pipeline
- `src/polygon_etl/cli.py`: Main CLI
- `src/polygon_etl/utils/`: Utilities and decorators

## License

This project is licensed under the terms of the MIT License. See the [LICENSE](LICENSE) file for details.

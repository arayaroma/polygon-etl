# Polygon ETL CLI Documentation

The Polygon ETL CLI is a command-line tool for extracting, transforming, and loading financial data from the Polygon.io API into PostgreSQL databases.

## Installation

```bash
pip install polygon-etl
```

Or for development:

```bash
git clone https://github.com/smallcaps-quant/polygon-etl.git
cd polygon-etl
pip install -e .
```

## Global Options

- `-v, --verbose`: Enable verbose logging for detailed output
- `-h, --help`: Show help message and exit

## Commands

The CLI provides three main commands:

### 1. `download` - Extract data from Polygon.io

Downloads financial data from the Polygon.io API and saves it locally.

#### Syntax

```bash
etl download --start-date YYYY-MM-DD --end-date YYYY-MM-DD [OPTIONS]
```

#### Required Arguments

- `--start-date YYYY-MM-DD`: Start date for data extraction (ISO format)
- `--end-date YYYY-MM-DD`: End date for data extraction (ISO format)

#### Optional Arguments

- `--dest PATH`: Destination directory for downloaded files (default: `data/raw`)
- `--workers N`: Number of parallel download threads (default: 4)
- `--dry-run`: List files that would be downloaded without actually downloading
- `--granularity {minute,daily}`: Data granularity to download (default: `daily`)
- `--force`: Redownload files even if they already exist

#### Examples

```bash
# Download daily data for a week
etl download --start-date 2024-01-01 --end-date 2024-01-07

# Download minute-level data with 8 workers
etl download --start-date 2024-01-01 --end-date 2024-01-01 \
  --granularity minute --workers 8

# Dry run to see what would be downloaded
etl download --start-date 2024-01-01 --end-date 2024-01-07 --dry-run

# Force redownload to custom directory
etl download --start-date 2024-01-01 --end-date 2024-01-01 \
  --dest /custom/path --force
```

### 2. `load` - Load data into PostgreSQL

Loads CSV.gz files into PostgreSQL database tables.

#### Syntax

```bash
etl load --schema SCHEMA --table TABLE [OPTIONS]
```

#### Required Arguments

- `--schema SCHEMA`: Target PostgreSQL schema name
- `--table {day_aggregates,minute_aggregates}`: Target PostgreSQL table name

#### Optional Arguments

- `--file-path PATH`: Path to a single CSV.gz file to load
- `--data-path PATH`: Directory to scan for CSV.gz files (default: `data`)
- `--workers N`: Number of parallel worker processes (default: 4)
- `--force`: Ignore already processed files and reload them

#### Examples

```bash
# Load all files from data directory into day_aggregates table
etl load --schema public --table day_aggregates

# Load a specific file
etl load --schema public --table day_aggregates \
  --file-path data/raw/day_aggs_v1/2024-01-01.csv.gz

# Load from custom directory with 8 workers
etl load --schema market_data --table minute_aggregates \
  --data-path /custom/data/path --workers 8

# Force reload all files
etl load --schema public --table day_aggregates --force
```

### 3. `pipeline` - Run complete ETL pipeline

Runs the complete ETL process: extract data from Polygon.io and load it into PostgreSQL.

#### Syntax

```bash
etl pipeline --start-date YYYY-MM-DD --end-date YYYY-MM-DD --schema SCHEMA --table TABLE [OPTIONS]
```

#### Required Arguments

- `--start-date YYYY-MM-DD`: Start date for data extraction
- `--end-date YYYY-MM-DD`: End date for data extraction
- `--schema SCHEMA`: Target PostgreSQL schema name
- `--table {day_aggregates,minute_aggregates}`: Target PostgreSQL table name

#### Optional Arguments

- `--dest PATH`: Destination directory for downloaded files (default: `data/raw`)
- `--workers N`: Number of parallel worker processes (default: 4)
- `--dry-run`: List files without downloading (extraction only)
- `--granularity {minute,daily}`: Data granularity (default: `daily`)
- `--force`: Redownload and reload files even if they exist

#### Examples

```bash
# Run complete pipeline for daily data
etl pipeline --start-date 2024-01-01 --end-date 2024-01-07 \
  --schema public --table day_aggregates

# Run pipeline for minute data with custom settings
etl pipeline --start-date 2024-01-01 --end-date 2024-01-01 \
  --schema market_data --table minute_aggregates \
  --granularity minute --workers 8

# Dry run pipeline to see what would be processed
etl pipeline --start-date 2024-01-01 --end-date 2024-01-07 \
  --schema public --table day_aggregates --dry-run
```

## Environment Configuration

The tool requires certain environment variables to be set:

### Required Environment Variables

Create a `.env` file in your working directory or set these environment variables:

```bash
# Polygon.io API configuration
POLYGON_API_KEY=your_polygon_api_key_here

# PostgreSQL database configuration
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=your_database_name
POSTGRES_USER=your_username
POSTGRES_PASSWORD=your_password

# Optional: AWS S3 configuration (if using S3 storage)
AWS_ACCESS_KEY_ID=your_aws_access_key
AWS_SECRET_ACCESS_KEY=your_aws_secret_key
AWS_DEFAULT_REGION=us-east-1
```

### Example .env file

```env
POLYGON_API_KEY=pk_test_your_api_key_here
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=market_data
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_password
```

## Data Formats

### Input Data

- **Source**: Polygon.io REST API
- **Granularity**: Daily aggregates or minute-level data
- **Format**: JSON responses converted to CSV.gz files

### Output Data

- **Format**: Compressed CSV files (CSV.gz)
- **Storage**: Local filesystem or S3 buckets
- **Database**: PostgreSQL tables

### Table Schemas

#### day_aggregates

Stores daily OHLCV data for stocks:

- `symbol`: Stock ticker symbol
- `date`: Trading date
- `open`: Opening price
- `high`: Highest price
- `low`: Lowest price
- `close`: Closing price
- `volume`: Trading volume

#### minute_aggregates

Stores minute-level OHLCV data for stocks:

- `symbol`: Stock ticker symbol
- `timestamp`: Minute timestamp
- `open`: Opening price for the minute
- `high`: Highest price for the minute
- `low`: Lowest price for the minute
- `close`: Closing price for the minute
- `volume`: Trading volume for the minute

## Common Workflows

### Daily Data Pipeline

```bash
# 1. Download daily data for the last week
etl download --start-date 2024-01-01 --end-date 2024-01-07 --granularity daily

# 2. Load into database
etl load --schema public --table day_aggregates

# Or run both steps at once:
etl pipeline --start-date 2024-01-01 --end-date 2024-01-07 \
  --schema public --table day_aggregates
```

### Minute Data Pipeline

```bash
# Download and load minute data for a single day
etl pipeline --start-date 2024-01-01 --end-date 2024-01-01 \
  --schema public --table minute_aggregates --granularity minute
```

### Backfill Historical Data

```bash
# Backfill daily data for the entire year 2023
etl pipeline --start-date 2023-01-01 --end-date 2023-12-31 \
  --schema public --table day_aggregates --workers 8
```

## Error Handling

The CLI provides detailed error messages and logging:

### Common Errors

1. **Invalid date format**: Ensure dates are in YYYY-MM-DD format
2. **Date range error**: Start date must be before or equal to end date
3. **Missing environment variables**: Check your .env file configuration
4. **Database connection errors**: Verify PostgreSQL connection settings
5. **API key errors**: Ensure valid Polygon.io API key is set

### Debugging

Use the `--verbose` flag for detailed logging:

```bash
etl --verbose pipeline --start-date 2024-01-01 --end-date 2024-01-01 \
  --schema public --table day_aggregates
```

## Performance Tips

1. **Parallel Processing**: Use `--workers` to increase parallelism
2. **Incremental Loading**: Use date ranges to load data incrementally
3. **Dry Runs**: Use `--dry-run` to preview operations before execution
4. **Force Refresh**: Use `--force` to reprocess existing data when needed

## Exit Codes

- `0`: Success
- `1`: General error (invalid arguments, configuration issues, etc.)
- `2`: Data processing error
- `3`: Database connection error

## Support

For issues and questions:

- GitHub Issues: https://github.com/smallcaps-quant/polygon-etl/issues
- Documentation: Check the README.md file
- API Documentation: Polygon.io API docs for data format details

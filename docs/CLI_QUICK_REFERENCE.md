# Polygon ETL CLI Quick Reference

## Installation

```bash
pip install polygon-etl
```

## Setup

Create `.env` file:

```env
POLYGON_API_KEY=your_api_key
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=your_db
POSTGRES_USER=your_user
POSTGRES_PASSWORD=your_password
```

## Quick Commands

### Download Data Only

```bash
# Daily data for a week
etl download --start-date 2024-01-01 --end-date 2024-01-07

# Minute data for one day
etl download --start-date 2024-01-01 --end-date 2024-01-01 --granularity minute
```

### Load Data Only

```bash
# Load all available daily data
etl load --schema public --table day_aggregates

# Load minute data
etl load --schema public --table minute_aggregates
```

### Complete Pipeline

```bash
# Daily pipeline
etl pipeline --start-date 2024-01-01 --end-date 2024-01-07 \
  --schema public --table day_aggregates

# Minute pipeline
etl pipeline --start-date 2024-01-01 --end-date 2024-01-01 \
  --schema public --table minute_aggregates --granularity minute
```

## Common Options

- `--workers N`: Parallel processing (default: 4)
- `--force`: Reprocess existing files
- `--dry-run`: Preview without executing
- `--verbose`: Detailed logging
- `--dest PATH`: Custom destination directory

## Table Options

- `day_aggregates`: Daily OHLCV data
- `minute_aggregates`: Minute-level OHLCV data

## Granularity Options

- `daily`: Daily aggregated data (default)
- `minute`: Minute-level data

## Examples by Use Case

### Backfill Historical Data

```bash
etl pipeline --start-date 2023-01-01 --end-date 2023-12-31 \
  --schema market_data --table day_aggregates --workers 8
```

### Real-time Daily Updates

```bash
etl pipeline --start-date $(date +%Y-%m-%d) --end-date $(date +%Y-%m-%d) \
  --schema public --table day_aggregates
```

### High-frequency Minute Data

```bash
etl pipeline --start-date 2024-01-01 --end-date 2024-01-01 \
  --schema public --table minute_aggregates --granularity minute --workers 16
```

### Development/Testing

```bash
# See what would be downloaded
etl download --start-date 2024-01-01 --end-date 2024-01-07 --dry-run

# Verbose logging for debugging
etl --verbose pipeline --start-date 2024-01-01 --end-date 2024-01-01 \
  --schema public --table day_aggregates
```

## Automatización con Cron (Simple)

### Script diario simple

```bash
# Crear script ejecutable
chmod +x scripts/daily-etl.sh

# Configurar cron job (todos los días a las 7:00 AM)
echo "0 7 * * * /ruta/completa/al/proyecto/scripts/daily-etl.sh >> /tmp/polygon-etl.log 2>&1" | crontab -

# Ejecutar manualmente
./scripts/daily-etl.sh

# Ejecutar para fecha específica
./scripts/daily-etl.sh 2024-01-15
```

### Variables de entorno (.env)

```env
POLYGON_API_KEY=tu_api_key
POSTGRES_HOST=localhost
POSTGRES_DB=tu_db
POSTGRES_USER=tu_usuario
POSTGRES_PASSWORD=tu_password
ETL_TABLE=day_aggregates
ETL_WORKERS=4
```

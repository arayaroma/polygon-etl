import pytest
from polygon_etl.cli import _loader_main


class Args:
    start_date = "2025-07-02"
    end_date = "2025-07-01"
    dest = "data/raw"
    granularity = "daily"
    dry_run = False
    force = False
    workers = 4
    schema = "temptest"
    table = "day_aggregates"
    file_path = "path/to/file.csv"
    data_path = "data"


def test_loader_main_missing_schema(monkeypatch):
    from polygon_etl.cli import _loader_main

    class Args:
        schema = None
        table = "day_aggregates"
        file_path = None
        data_path = "data"
        workers = 4
        force = False

    args = Args()
    with pytest.raises(SystemExit) as exc:
        _loader_main(args)
    assert exc.value.code == 1


def test_loader_main_missing_table():
    args = Args()
    args.table = ""
    with pytest.raises(SystemExit) as exc:
        _loader_main(args)
    assert exc.value.code == 1


def test_loader_main_load_file():
    args = Args()
    args.file_path = "path/to/file.csv"
    result = _loader_main(args)
    assert result["count"] == 1


def test_loader_main_ingest_directory():
    args = Args()
    args.data_path = "data"
    args.file_path = ""
    result = _loader_main(args)
    assert result["count"] == 2

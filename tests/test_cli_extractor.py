import pytest
from polygon_etl.cli import _extractor_main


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


def test_extractor_main_valid_date_range():
    args = Args()
    args.start_date = "2025-07-01"
    args.end_date = "2025-07-02"
    _extractor_main(args)


def test_extractor_main_invalid_date_range():
    args = Args()
    args.start_date = "2025-07-02"
    args.end_date = "2025-07-01"
    with pytest.raises(SystemExit):
        _extractor_main(args)


def test_extractor_main_same_start_and_end_date(monkeypatch):
    args = Args()
    args.start_date = args.end_date = "2025-07-01"

    out = _extractor_main(args)
    assert out["count"] == 2


def test_extractor_main_invalid_date_format():
    args = Args()
    args.end_date = "01-07-2025"
    with pytest.raises(SystemExit) as exc:
        _extractor_main(args)
    assert exc.value.code == 1


def test_extractor_main_count_files():
    args = Args()
    args.start_date = "2025-07-01"
    args.end_date = "2025-07-02"
    result = _extractor_main(args)
    assert result["count"] == 2

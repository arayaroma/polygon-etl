import pytest
from polygon_etl.cli import main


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


def test_download_command(monkeypatch):
    called = {}

    def fake_download_main(args):
        called["args"] = args

    monkeypatch.setattr("polygon_etl.cli._extractor_main", fake_download_main, raising=False)

    args_list = ["download", "--start-date", "2025-07-01", "--end-date", "2025-07-02"]
    main(argv=args_list)
    assert called["args"].start_date == "2025-07-01"
    assert called["args"].end_date == "2025-07-02"


def test_load_command(monkeypatch):
    called = {}

    def fake_load_main(args):
        called["args"] = args

    monkeypatch.setenv("PGHOST", "localhost")
    monkeypatch.setattr("polygon_etl.cli._loader_main", fake_load_main, raising=False)

    args_list = ["load", "--schema", "raw", "--table", "day_aggregates"]
    main(argv=args_list)
    assert called["args"].schema == "raw"
    assert called["args"].table == "day_aggregates"


def test_no_command_exits(capsys):
    with pytest.raises(SystemExit) as exc:
        main(argv=[])
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "usage:" in captured.out

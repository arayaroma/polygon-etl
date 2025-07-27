import pytest, pathlib
from polygon_etl.cli import pipeline_command


def make_args(**overrides):
    class Args:
        start_date = "2025-07-01"
        end_date = "2025-07-02"
        dest = "data/raw"
        granularity = "daily"
        dry_run = True
        force = True
        workers = 8
        schema = "temptest"
        table = "day_aggregates"
        file_path = "path/to/file.csv"

    args = Args()
    for k, v in overrides.items():
        setattr(args, k, v)
    return args


def test_pipeline_inverted_dates_exits():
    args = make_args()
    args.start_date, args.end_date = "2025-07-02", "2025-07-01"
    with pytest.raises(SystemExit) as exc:
        pipeline_command(args)
    assert exc.value.code == 1


def test_pipeline_command_invalid_dates():
    args = make_args()
    args.start_date, args.end_date = "2025-07-01", "2025-06-02"
    with pytest.raises(SystemExit) as exc:
        pipeline_command(args)
    assert exc.value.code == 1


def test_pipeline_command_invalid_date_format():
    args = make_args()
    args.start_date = "01-02-2023"
    with pytest.raises(SystemExit) as exc:
        pipeline_command(args)
    assert exc.value.code == 1


def test_pipeline_command_builds_params_and_logs_success(patch_pipeline, capsys):
    # Arrange: valid dates
    args = make_args(start_date="2025-07-01", end_date="2025-07-02")

    # Act
    pipeline_command(args)

    # Assert extractor & loader got correct params
    ep = patch_pipeline["extract_params"]
    assert ep.start_date.isoformat() == args.start_date
    assert ep.end_date.isoformat() == args.end_date
    assert ep.dest == pathlib.Path(args.dest)
    assert ep.granularity == args.granularity
    assert ep.dry_run is True
    assert ep.force is True
    assert ep.workers == 8

    lp = patch_pipeline["load_params"]
    assert lp.schema == args.schema
    assert lp.table == args.table

    assert patch_pipeline["trace_id"] == "fixed-trace"

    # And verify the structlog JSON went to stdout
    out = capsys.readouterr().out
    assert '"event": "pipeline.success"' in out
    assert '"files": ["file1.csv", "file2.csv"]' in out


@pytest.mark.parametrize(
    "bad_args",
    [
        {"start_date": "2025-07-03", "end_date": "2025-07-02"},  # start > end
        {"start_date": "bad-format", "end_date": "2025-07-02"},  # invalid format
        {"schema": None},  # missing schema
        {"table": None},  # missing table
    ],
)
def test_pipeline_command_invalid(bad_args):
    # build defaults then override the bad one(s)
    args = make_args(**bad_args)
    with pytest.raises(SystemExit) as exc:
        pipeline_command(args)
    # All error branches call sys.exit(1)
    assert exc.value.code == 1

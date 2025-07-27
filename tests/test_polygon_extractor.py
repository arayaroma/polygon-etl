import pytest, boto3
from datetime import date
from pathlib import Path
from botocore.exceptions import ClientError

import polygon_etl.extractors.polygon as poly_mod
from polygon_etl.extractors.polygon import PolygonExtractor
from polygon_etl.utils.interfaces import ExtractorParams


class FakeClient:
    def __init__(self, to_raise=None):
        self.to_raise = to_raise
        self.downloaded = []

    def download_file(self, bucket, key, filename, Config=None):
        if isinstance(self.to_raise, dict):
            raise ClientError(self.to_raise, "GetObject")
        if isinstance(self.to_raise, Exception):
            raise self.to_raise

        Path(filename).write_text("dummy")
        self.downloaded.append((bucket, key, filename))


@pytest.fixture
def extract_params(tmp_path):
    """
    Returns an ExtractorParams for a single‐day range,
    pointing at tmp_path so extract_one will write to disk there.
    """
    return ExtractorParams(
        start_date=date.fromisoformat("2025-07-01"),
        end_date=date.fromisoformat("2025-07-01"),
        dest=tmp_path,
        granularity="daily",
        dry_run=False,
        force=False,
        workers=1,
    )


@pytest.fixture
def extractor():
    return PolygonExtractor(workers=1, s3_client=None)


@pytest.fixture(autouse=True)
def stub_load_dotenv(monkeypatch):
    monkeypatch.setattr(poly_mod, "load_dotenv", lambda: None)
    yield


def test_s3_client_raises_if_env_missing(monkeypatch):
    monkeypatch.delenv("POLYGON_S3_ACCESS_KEY", raising=False)
    monkeypatch.delenv("POLYGON_S3_SECRET_KEY", raising=False)

    extractor = PolygonExtractor()
    with pytest.raises(ValueError) as exc:
        _ = extractor.s3_client()

    assert "Export POLYGON_S3_ACCESS_KEY and POLYGON_S3_SECRET_KEY first." in str(exc.value)


def test_s3_client_calls_boto3_with_correct_args(monkeypatch):
    monkeypatch.setenv("POLYGON_S3_ACCESS_KEY", "AKIA_TEST")
    monkeypatch.setenv("POLYGON_S3_SECRET_KEY", "SECRET_TEST")

    called = {}

    def fake_client(service_name, **kwargs):
        called["service"] = service_name
        called["kwargs"] = kwargs
        return "BOB_CLIENT"

    monkeypatch.setattr(boto3, "client", fake_client)

    extractor = PolygonExtractor()
    client = extractor.s3_client()

    assert client == "BOB_CLIENT"

    assert called["service"] == "s3"

    assert called["kwargs"]["aws_access_key_id"] == "AKIA_TEST"
    assert called["kwargs"]["aws_secret_access_key"] == "SECRET_TEST"

    assert called["kwargs"]["endpoint_url"] == extractor.ENDPOINT


def test_extract_one_success(tmp_path, extractor):
    fake = FakeClient(to_raise=None)
    extractor._s3_client = fake

    key = "foo.csv.gz"
    result = extractor.extract_one(fake, key, tmp_path)
    assert result == key

    # file was created on disk
    assert (tmp_path / key).exists()

    # and our fake client recorded the call
    assert fake.downloaded == [(extractor.BUCKET, key, str(tmp_path / key))]


@pytest.mark.parametrize(
    "code,level,event_name",
    [
        (404, "warning", "extractor.download.file_not_found"),
        (500, "error", "extractor.download.error"),
    ],
)
def test_extract_one_client_error(tmp_path, extractor, capsys, code, level, event_name):
    fake = FakeClient(to_raise={"Error": {"Code": str(code)}})
    extractor._s3_client = fake

    out = extractor.extract_one(fake, "missing.csv.gz", tmp_path)
    assert out == ""

    captured = capsys.readouterr().out

    assert f'"event": "{event_name}"' in captured
    assert f'"level": "{level}"' in captured


def test_extract_one_unexpected_exception(tmp_path, extractor, capsys):
    fake = FakeClient(to_raise=RuntimeError("boom"))
    extractor._s3_client = fake

    out = extractor.extract_one(fake, "bar.csv.gz", tmp_path)
    assert out == ""

    captured = capsys.readouterr().out
    assert '"event": "extractor.download.unexpected_error"' in captured
    assert '"level": "error"' in captured


def test_extract_dry_run_prints_keys(monkeypatch, capsys, extractor, extract_params):
    monkeypatch.setattr(
        poly_mod.PolygonExtractor,
        "daterange",
        lambda self, s, e: [date(2025, 7, 1), date(2025, 7, 2)],
    )

    params = ExtractorParams(**{**extract_params.__dict__, "dry_run": True})

    itr = extractor.extract(params)
    out = capsys.readouterr().out.splitlines()

    assert len(out) == 3
    assert '"total": 2' in out[0]
    assert '"event": "extractor.dry_run"' in out[0]

    expected_keys = [
        "us_stocks_sip/day_aggs_v1/2025/07/2025-07-01.csv.gz",
        "us_stocks_sip/day_aggs_v1/2025/07/2025-07-02.csv.gz",
    ]
    assert out[1:] == expected_keys

    assert list(itr) == []

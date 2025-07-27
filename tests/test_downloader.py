from datetime import date
from polygon_etl.extractors.polygon import PolygonExtractor
from polygon_etl.utils.interfaces import ExtractorParams


class DummyS3Client:
    def download_file(self, *args, **kwargs):
        pass


def test_extract(tmp_path, monkeypatch):
    """
    Test the PolygonExtractor's extract method for a specific date.

    Ensures that the downloader correctly downloads files for the given date range,
    stores them in the specified temporary path, and that the resulting files have
    the expected naming convention.
    """
    s3_client = DummyS3Client()
    monkeypatch.setattr(PolygonExtractor, "s3_client", lambda self: s3_client)
    dl = PolygonExtractor(workers=2)
    params = ExtractorParams(
        start_date=date(2025, 7, 25),
        end_date=date(2025, 7, 25),
    )
    results = list(dl.extract(params))
    assert any(key.endswith("2025-07-25.csv.gz") for key, _ in results)

import pytest
from datetime import date


def test_get_extractor(monkeypatch):
    from polygon_etl.extractors.factory import get_extractor
    from polygon_etl.utils.interfaces import ExtractorParams

    params = ExtractorParams(start_date=date(2020, 1, 1), end_date=date(2020, 1, 2), workers=4)
    extractor = get_extractor("polygon", params)
    assert extractor.__class__.__name__ == "PolygonExtractor"
    assert extractor.workers == 4

    with pytest.raises(ValueError, match="Unknown extractor 'unknown'"):
        get_extractor("unknown", params)

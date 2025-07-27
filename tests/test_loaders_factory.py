import pytest


def test_get_loader(monkeypatch):
    from polygon_etl.loaders.factory import get_loader
    from polygon_etl.utils.interfaces import LoaderParams

    params = LoaderParams(schema="raw", table="day_aggregates", timezone="UTC")
    loader = get_loader("postgres", params)
    assert loader.__class__.__name__ == "PostgresLoader"
    assert loader.schema == "raw"
    assert loader.table == "day_aggregates"

    with pytest.raises(ValueError, match="Unknown loader 'unknown'"):
        get_loader("unknown", params)

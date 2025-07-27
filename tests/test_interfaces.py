import pytest
from datetime import date
from pathlib import Path

from polygon_etl.utils.interfaces import (
    AbstractExtractor,
    AbstractTransformer,
    AbstractLoader,
    ExtractorParams,
    LoaderParams,
)


def test_AbstractExtractor_extract_not_implemented():
    class DummyExtractor(AbstractExtractor):
        def extract(self, params):
            return super().extract(params)  # pyright: ignore[reportAbstractUsage]

    inst = DummyExtractor()
    params = ExtractorParams(
        start_date=date.today(),
        end_date=date.today(),
        dest=Path("/tmp"),
        granularity="daily",
        dry_run=False,
        force=False,
        workers=1,
    )
    with pytest.raises(NotImplementedError) as exc:
        inst.extract(params)
    assert "Subclasses must implement this method." in str(exc.value)


def test_AbstractTransformer_transform_not_implemented():
    class DummyTransformer(AbstractTransformer):
        def transform(self, raw_path):
            # delega en el método base
            return super().transform(raw_path)  # pyright: ignore[reportAbstractUsage]

    inst = DummyTransformer()
    with pytest.raises(NotImplementedError) as exc:
        inst.transform(Path("/tmp/foo.csv"))
    assert "Subclasses must implement this method." in str(exc.value)


def test_AbstractLoader_load_not_implemented():
    class DummyLoader(AbstractLoader):
        def load(self, file_path, params):
            # delega en el método base
            return super().load(file_path, params)  # pyright: ignore[reportAbstractUsage]

    inst = DummyLoader()
    dummy_params = LoaderParams(schema="s", table="t")
    with pytest.raises(NotImplementedError) as exc:
        inst.load("some/path.csv", dummy_params)
    assert "Subclasses must implement this method." in str(exc.value)

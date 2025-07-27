import uuid, pytest
from types import SimpleNamespace
from datetime import date
from pathlib import Path


import polygon_etl.pipeline as pipe_mod
from polygon_etl.pipeline import ETLPipeline
from polygon_etl.utils.interfaces import ExtractorParams, LoaderParams


@pytest.fixture(autouse=True)
def fixed_uuid(monkeypatch):
    monkeypatch.setattr(uuid, "uuid4", lambda: SimpleNamespace(hex="TRACEID"))


def make_params(tmp_path):
    """Helper para crear ExtractorParams y LoaderParams de ejemplo."""
    ep = ExtractorParams(
        start_date=date.fromisoformat("2025-07-01"),
        end_date=date.fromisoformat("2025-07-01"),
        dest=tmp_path,
        granularity="daily",
        dry_run=False,
        force=False,
        workers=1,
    )
    lp = LoaderParams(schema="myschema", table="mytable")
    return ep, lp


def test_init_with_provided_extractor_loader():
    ep, lp = make_params(Path("."))
    dummy_ext = object()
    dummy_loader = object()
    p = ETLPipeline(ep, lp, extractor=dummy_ext, loader=dummy_loader, trace_id="CUSTOM")
    assert p.extract_params is ep
    assert p.load_params is lp
    assert p.extractor is dummy_ext
    assert p.loader is dummy_loader
    assert p.trace_id == "CUSTOM"
    assert p.loaded == []


def test_init_uses_default_getters(monkeypatch):
    ep, lp = make_params(Path("."))
    # patch get_extractor and get_loader
    monkeypatch.setattr(pipe_mod, "get_extractor", lambda name, params: "EXT")
    monkeypatch.setattr(pipe_mod, "get_loader", lambda name, params: "LOD")

    p = ETLPipeline(ep, lp)
    assert p.extractor == "EXT"
    assert p.loader == "LOD"
    assert p.trace_id == "TRACEID"
    assert p.loaded == []


def test_run_happy_path(monkeypatch, tmp_path, capsys):
    ep, lp = make_params(tmp_path)

    # dummy extractor returns two files
    class DummyExt:
        def extract(self, params):
            yield ("k1", Path(tmp_path / "f1.csv"))
            yield ("k2", Path(tmp_path / "f2.csv"))

    calls = []

    class DummyLoader:
        def load(self, file_path, params):
            calls.append(file_path)
            return len(calls) * 10

    p = ETLPipeline(ep, lp, extractor=DummyExt(), loader=DummyLoader(), trace_id=None)

    count = p.run()

    # should process two files
    assert count == 2

    # should have called load twice
    out = capsys.readouterr().out

    # should log extract.start twice (once for each file)
    assert out.count('"event": "pipeline.extract.start"') == 2

    # should log load.success twice with rows count
    assert out.count('"event": "pipeline.load.success"') == 2

    # And finally a pipeline.success
    assert '"event": "pipeline.success"' in out


def test_run_non_int_rows(monkeypatch, tmp_path, capsys):
    ep, lp = make_params(tmp_path)

    class DummyExt:
        def extract(self, params):
            yield ("only", Path(tmp_path / "single.csv"))

    class DummyLoader:
        def load(self, file_path, params):
            return {"foo": "bar"}

    p = ETLPipeline(ep, lp, extractor=DummyExt(), loader=DummyLoader(), trace_id=None)

    count = p.run()
    assert count == 1

    out = capsys.readouterr().out
    assert '"rows"' not in out
    assert '"event": "pipeline.load.success"' in out


def test_run_loader_exception(monkeypatch, tmp_path, capsys):
    ep, lp = make_params(tmp_path)

    class DummyExt:
        def extract(self, params):
            yield ("bad", Path(tmp_path / "none.csv"))

    class DummyLoader:
        def load(self, file_path, params):
            raise RuntimeError("flop")

    p = ETLPipeline(ep, lp, extractor=DummyExt(), loader=DummyLoader(), trace_id=None)

    count = p.run()

    assert count == 0

    out = capsys.readouterr().out

    assert out.count('"event": "pipeline.extract.start"') == 1

    assert '"event": "pipeline.load.success"' not in out

    assert '"event": "pipeline.success"' in out

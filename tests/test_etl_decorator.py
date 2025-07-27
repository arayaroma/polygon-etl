import re, time, uuid, pytest
from types import SimpleNamespace

from polygon_etl.utils.decorators.etl_decorator import etl_command


@pytest.fixture(autouse=True)
def patch_time_and_uuid(monkeypatch):
    # Fijamos dos llamadas a time.time(): start=1.0, end=1.2
    seq = iter([1.0, 1.2])
    monkeypatch.setattr(time, "time", lambda: next(seq))
    # Fijamos uuid4().hex
    monkeypatch.setattr(uuid, "uuid4", lambda: SimpleNamespace(hex="TRACEID"))
    yield


class Args:
    def __init__(self, alpha="a", beta=2):
        self.alpha = alpha
        self.beta = beta


@etl_command("foo", component="testcomp")
def cmd_returns_int(args: Args):
    return 42


def test_etl_command_success_int(capsys):
    args = Args()
    res = cmd_returns_int(args)
    assert res == 42

    out = capsys.readouterr().out

    # evento start
    assert '"event": "foo.start"' in out

    # campos de args con posibles espacios
    assert re.search(r'"alpha"\s*:\s*"a"', out)
    assert re.search(r'"beta"\s*:\s*2', out)

    # evento success
    assert '"event": "foo.success"' in out

    # duration_ms numérico
    m = re.search(r'"duration_ms"\s*:\s*(\d+)', out)
    assert m, "duration_ms not found"
    assert int(m.group(1)) >= 0


@etl_command("bar", component="testcomp")
def cmd_returns_dict(args: Args):
    return {"x": 10, "y": "yes"}


def test_etl_command_success_dict(capsys):
    args = Args()
    res = cmd_returns_dict(args)
    assert res == {"x": 10, "y": "yes"}

    out = capsys.readouterr().out
    assert '"event": "bar.start"' in out
    assert '"event": "bar.success"' in out

    # payload con regex
    assert re.search(r'"x"\s*:\s*10', out)
    assert re.search(r'"y"\s*:\s*"yes"', out)

    # duration_ms presente
    assert '"duration_ms"' in out


@etl_command("baz", component="testcomp")
def cmd_interrupt(args: Args):
    raise KeyboardInterrupt()


def test_etl_command_interrupted(capsys):
    args = Args()
    with pytest.raises(SystemExit) as exc:
        cmd_interrupt(args)
    assert exc.value.code == 1

    out = capsys.readouterr().out
    # Debe haber baz.start y baz.interrupted
    assert '"event": "baz.start"' in out
    assert '"event": "baz.interrupted"' in out
    # No debe haber baz.success ni baz.failure
    assert "baz.success" not in out and "baz.failure" not in out


@etl_command("quux", component="testcomp")
def cmd_failure(args: Args):
    raise RuntimeError("fail me")


def test_etl_command_failure(capsys):
    args = Args()
    with pytest.raises(SystemExit) as exc:
        cmd_failure(args)
    assert exc.value.code == 1

    out = capsys.readouterr().out
    # Debe loguear quux.start y quux.failure
    assert '"event": "quux.start"' in out
    assert '"event": "quux.failure"' in out
    # No debe haber quux.success ni quux.interrupted
    assert "quux.success" not in out and "quux.interrupted" not in out

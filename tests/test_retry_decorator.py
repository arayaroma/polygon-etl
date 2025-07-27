import time, random, pytest
from types import SimpleNamespace
from polygon_etl.utils.decorators.retry_decorator import retry_backoff


@pytest.fixture(autouse=True)
def patch_sleep_and_jitter(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)
    monkeypatch.setattr(random, "uniform", lambda a, b: 0.01)
    yield


@retry_backoff(max_retries=3, base_delay=0.1, max_delay=0.5, exceptions=(ValueError,))
def always_succeeds(x):
    return x * 2


def test_immediate_success(capsys):
    res = always_succeeds(3)
    assert res == 6

    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert "retry.attempt_failed" not in out
    assert "retry.max_retries_exceeded" not in out


counter = SimpleNamespace(n=0)


@retry_backoff(max_retries=3, base_delay=0.1, max_delay=0.5, exceptions=(ValueError,))
def fail_once_then_succeed(x):
    if counter.n == 0:
        counter.n += 1
        raise ValueError("fail #1")
    return x + 10


def test_retry_once_then_success(capsys):
    counter.n = 0
    res = fail_once_then_succeed(5)
    assert res == 15

    captured = capsys.readouterr()
    out = captured.out + captured.err

    assert out.count("retry.attempt_failed") == 1
    assert "retry.max_retries_exceeded" not in out


@retry_backoff(max_retries=2, base_delay=0.1, max_delay=0.5, exceptions=(ValueError,))
def always_fails(x):
    raise ValueError("always bad")


def test_retry_exceeded_raises(capsys):
    with pytest.raises(ValueError):
        always_fails(42)

    captured = capsys.readouterr()
    out = captured.out + captured.err

    assert out.count("retry.attempt_failed") == 2
    assert "retry.max_retries_exceeded" in out

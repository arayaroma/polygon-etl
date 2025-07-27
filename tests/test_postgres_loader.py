import concurrent.futures, os, gzip, pytest, psycopg2
import time
from types import SimpleNamespace


import polygon_etl.loaders.postgres as pg_mod
from polygon_etl.loaders.postgres import PostgresLoader, COPY_CMD_TEMPLATE
from polygon_etl.utils.interfaces import LoaderParams


class DummyFuture:
    def __init__(self, fn, *args):
        self._fn = fn
        self._args = args

    def result(self):
        return self._fn(*self._args)

    def __hash__(self):
        return hash(self._args)

    def __eq__(self, other):
        return isinstance(other, DummyFuture) and self._args == other._args


class SeqExec:
    def __init__(self, max_workers):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def submit(self, fn, *args):
        return DummyFuture(fn, *args)


class FakeCursorExist:
    def __init__(self, has_row: bool):
        self.has_row = has_row
        self.queries = []

    def execute(self, query, params=None):
        self.queries.append((query, params))

    def fetchone(self):
        return (1,) if self.has_row else None

    def close(self):
        pass


class FakeCursorCopy:
    def __init__(self):
        self.copied = False

    def copy_expert(self, copy_cmd, buf):
        # Assert the COPY command is well‐formed
        assert COPY_CMD_TEMPLATE.strip().startswith("COPY")
        self.copied = True

    def close(self):
        pass


class FakeConnection:
    """Generic fake connection that returns a given cursor."""

    def __init__(self, cursor, should_commit=True):
        self._cursor = cursor
        self.committed = False
        self.rolledback = False
        self.should_commit = should_commit

    def cursor(self):
        return self._cursor

    def commit(self):
        if self.should_commit:
            self.committed = True

    def rollback(self):
        self.rolledback = True

    def close(self):
        pass


@pytest.fixture(autouse=True)
def stub_dotenv(monkeypatch):
    import dotenv

    monkeypatch.setattr(pg_mod, "load_dotenv", lambda *a, **k: None)
    yield


def test_make_conn_with_dsn(monkeypatch):
    loader = PostgresLoader("sch", "tbl")
    os.environ["PG_DSN"] = "dbname=test user=me"
    called = {}

    def fake_connect(dsn=None):
        called["dsn"] = dsn
        return "CONN"

    monkeypatch.setattr(psycopg2, "connect", fake_connect)

    conn = loader.make_conn()
    assert conn == "CONN"
    assert called["dsn"] == os.environ["PG_DSN"]


def test_make_conn_missing_env(monkeypatch, capsys):
    loader = PostgresLoader("s", "t")

    for var in ["PG_DSN", "PGHOST", "PGUSER", "PGPASSWORD", "PGDATABASE"]:
        monkeypatch.delenv(var, raising=False)

    with pytest.raises(RuntimeError) as exc:
        loader.make_conn()
    assert "Missing env vars" in str(exc.value)

    out = capsys.readouterr().out
    assert '"event": "loader.missing_env_vars"' in out
    assert '"missing":' in out


def test_make_conn_default(monkeypatch):
    loader = PostgresLoader("s", "t")
    monkeypatch.setenv("PGHOST", "h")
    monkeypatch.setenv("PGUSER", "u")
    monkeypatch.setenv("PGPASSWORD", "p")
    monkeypatch.setenv("PGDATABASE", "d")
    monkeypatch.delenv("PG_DSN", raising=False)

    called = {}
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **k: called.setdefault("ok", True))
    conn = loader.make_conn()
    assert called.get("ok", False) is True


def test_get_processed_files_success(monkeypatch, capsys):
    loader = PostgresLoader("s", "t")
    rows = [("f1.csv",), ("f2.csv",)]
    fake_cur = SimpleNamespace(execute=lambda q: None, fetchall=lambda: rows, close=lambda: None)
    fake_conn = SimpleNamespace(cursor=lambda: fake_cur, close=lambda: None)
    monkeypatch.setattr(loader, "make_conn", lambda: fake_conn)

    processed = loader.get_processed_files()
    assert processed == {"f1.csv", "f2.csv"}
    out = capsys.readouterr().out
    assert '"event": "loader.processed_files.found"' in out
    assert '"count": 2' in out


def test_get_processed_files_error(monkeypatch, capsys):
    loader = PostgresLoader("s", "t")

    class BrokenCur:
        def execute(self, q):
            raise RuntimeError("boom")

        def close(self):
            pass

    fake_conn = SimpleNamespace(cursor=lambda: BrokenCur(), close=lambda: None)
    monkeypatch.setattr(loader, "make_conn", lambda: fake_conn)

    processed = loader.get_processed_files()
    assert processed == set()
    out = capsys.readouterr().out
    assert '"event": "loader.processed_files.error"' in out


@pytest.fixture
def sample_gz(tmp_path):

    data = "ticker,volume\nA,100\nB,200\n"
    p = tmp_path / "test.csv.gz"
    with gzip.open(p, "wt") as f:
        f.write(data)
    return str(p)


def test_load_skip(monkeypatch, sample_gz):
    loader = PostgresLoader("sch", "tbl")

    conn1 = FakeConnection(FakeCursorExist(has_row=True))
    monkeypatch.setenv("PGHOST", "h")
    monkeypatch.setenv("PGUSER", "u")
    monkeypatch.setenv("PGPASSWORD", "p")
    monkeypatch.setenv("PGDATABASE", "d")
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **k: conn1)

    count = loader.load(sample_gz, LoaderParams("sch", "tbl"))
    assert count == 0


def test_load_success(monkeypatch, sample_gz):
    loader = PostgresLoader("sch", "tbl")

    conn_exist = FakeConnection(FakeCursorExist(has_row=False))
    conn_copy = FakeConnection(FakeCursorCopy())
    monkeypatch.setenv("PGHOST", "h")
    monkeypatch.setenv("PGUSER", "u")
    monkeypatch.setenv("PGPASSWORD", "p")
    monkeypatch.setenv("PGDATABASE", "d")

    conns = [conn_exist, conn_copy]
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **k: conns.pop(0))

    rows = loader.load(sample_gz, LoaderParams("sch", "tbl"))

    assert rows == 2
    assert conn_copy.committed is True


def test_ingest_directory_no_files(tmp_path):
    loader = PostgresLoader("s", "t")
    result = loader.ingest_directory(str(tmp_path), workers=2, force=True)
    assert result is None


def test_ingest_directory_with_files(monkeypatch, tmp_path):
    import gzip

    for name in ("a.csv.gz", "b.csv.gz"):
        with gzip.open(tmp_path / name, "wt") as f:
            f.write("x,y\n1,2\n")

    loaded = []

    class DummyLoader(PostgresLoader):
        def load(self, file_path, params):
            loaded.append(file_path)
            return 1

    loader = DummyLoader("s", "t")
    monkeypatch.setattr(loader, "get_processed_files", lambda: set())

    monkeypatch.setattr(
        concurrent.futures, "as_completed", lambda futures, *args, **kwargs: futures.keys()
    )

    loader.ingest_directory(str(tmp_path), workers=2, force=False, executor_cls=SeqExec)

    assert set(loaded) == {str(tmp_path / "a.csv.gz"), str(tmp_path / "b.csv.gz")}


@pytest.fixture(autouse=True)
def patch_sleep(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)
    yield


@pytest.fixture(autouse=True)
def patch_executor(monkeypatch):
    monkeypatch.setattr(concurrent.futures, "ProcessPoolExecutor", SeqExec)
    monkeypatch.setattr(concurrent.futures, "as_completed", lambda futures, *a, **k: futures.keys())
    yield


def write_csv(path, content="x,y\n1,2\n"):
    with gzip.open(path, "wt") as f:
        f.write(content)


def test_ingest_directory_default_executor_success(tmp_path, capsys):
    write_csv(tmp_path / "one.csv.gz")
    write_csv(tmp_path / "two.csv.gz")

    loaded = []

    class DummyLoader(PostgresLoader):
        def load(self, file_path, params):
            loaded.append(file_path)
            return 1

    loader = DummyLoader("sch", "tbl")
    loader.get_processed_files = lambda: set()

    loader.ingest_directory(str(tmp_path), workers=2, force=False)

    assert set(loaded) == {
        str(tmp_path / "one.csv.gz"),
        str(tmp_path / "two.csv.gz"),
    }

    out = capsys.readouterr().out
    assert '"event": "loader.ingest_directory.discover"' in out
    assert '"event": "loader.ingest_directory.plan"' in out
    assert '"event": "loader.ingest_directory.success"' in out
    assert '"processed": 2' in out


def test_ingest_directory_processing_error(tmp_path, capsys):
    write_csv(tmp_path / "fail.csv.gz")

    class FailingLoader(PostgresLoader):
        def load(self, file_path, params):
            raise RuntimeError("boom")

    loader = FailingLoader("sch", "tbl")
    loader.get_processed_files = lambda: set()

    loader.ingest_directory(str(tmp_path), workers=1, force=False)

    out = capsys.readouterr().out
    assert '"event": "loader.ingest_directory.error"' in out
    assert '"event": "loader.ingest_directory.success"' in out
    assert '"processed": 1' in out


def test_load_read_error_then_success(monkeypatch, sample_gz, capsys):
    """
    Simula que cur.execute() lanza, dispara loader.load.read.error,
    luego el COPY va bien y acaba en loader.load.success.
    """

    class ErrorCursor:
        def execute(self, q, params=None):
            raise RuntimeError("read failure")

        def fetchone(self):  # no se usa porque execute ya falla
            return None

        def close(self):
            pass

    conn1 = FakeConnection(cursor=ErrorCursor(), should_commit=True)
    conn2 = FakeConnection(cursor=FakeCursorCopy(), should_commit=True)

    conns = [conn1, conn2]
    monkeypatch.setenv("PGHOST", "h")
    monkeypatch.setenv("PGUSER", "u")
    monkeypatch.setenv("PGPASSWORD", "p")
    monkeypatch.setenv("PGDATABASE", "d")
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **k: conns.pop(0))

    loader = PostgresLoader("sch", "tbl")
    rows = loader.load(sample_gz, LoaderParams("sch", "tbl"))

    assert rows == 2

    out = capsys.readouterr().out

    assert '"event": "loader.load.read.error"' in out
    assert '"event": "loader.load.success"' in out


def test_load_copy_error(monkeypatch, sample_gz, capsys):
    """
    Simula que el primer fetchone() pasa (no skip),
    pero la llamada a cur.copy_expert falla y dispara loader.load.error.
    """

    conn_exist = FakeConnection(cursor=FakeCursorExist(has_row=False), should_commit=True)

    class BadCopyCursor:
        def copy_expert(self, cmd, buf):
            raise RuntimeError("copy failure")

        def close(self):
            pass

    conn_copy = FakeConnection(cursor=BadCopyCursor(), should_commit=False)

    conns = [conn_exist, conn_copy]
    monkeypatch.setenv("PGHOST", "h")
    monkeypatch.setenv("PGUSER", "u")
    monkeypatch.setenv("PGPASSWORD", "p")
    monkeypatch.setenv("PGDATABASE", "d")
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **k: conns.pop(0))

    loader = PostgresLoader("sch", "tbl")
    with pytest.raises(RuntimeError):
        loader.load(sample_gz, LoaderParams("sch", "tbl"))

    out = capsys.readouterr().out

    assert '"event": "loader.load.error"' in out

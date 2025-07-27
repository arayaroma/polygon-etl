import os, boto3, pytest, uuid
from types import SimpleNamespace
from moto import mock_aws


@pytest.fixture(scope="function")
def aws_credentials():
    """
    Pytest fixture that sets environment variables to mock AWS credentials for testing.
    This ensures that boto3 and Moto use these dummy credentials instead of real ones.
    """
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["AWS_SECURITY_TOKEN"] = "testing"
    os.environ["AWS_SESSION_TOKEN"] = "testing"
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"


@pytest.fixture(scope="function")
def s3_client(aws_credentials):
    """
    Pytest fixture that provides a mocked S3 client using Moto.
    It creates a mock S3 bucket named 'flatfiles' and uploads a dummy CSV object for testing.
    This allows tests to interact with S3 resources without making real AWS calls.
    """
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket="flatfiles")
        content = b"header1,header2\nvalue1,value2\n"
        client.put_object(
            Bucket="flatfiles",
            Key="us_stocks_sip/day_aggs_v1/2025/07/2025-07-25.csv.gz",
            Body=content,
        )
        yield client


# Patch the CLI commands to use dummies for testing
@pytest.fixture(autouse=True)
def patch_pipeline(monkeypatch):
    from polygon_etl.utils.interfaces import ExtractorParams, LoaderParams

    captured = {}

    class DummyExtractor:
        def __init__(self, name, params):
            assert name == "polygon"
            assert isinstance(params, ExtractorParams)

        def extract(self, params):
            return [("file1.csv", "path/to/file1"), ("file2.csv", "path/to/file2")]

    class DummyLoader:
        def __init__(self, name, params):
            assert name == "postgres"
            assert isinstance(params, LoaderParams)
            self.loaded = []

        def load(self, file_path, params):
            self.loaded.append((file_path, params))

        def ingest_directory(self, data_path, workers, force):
            return 2

    class DummyPipeline:
        def __init__(self, extract_params, load_params, trace_id=None):
            captured["extract_params"] = extract_params
            captured["load_params"] = load_params
            captured["trace_id"] = trace_id

        def run(self):
            return ["file1.csv", "file2.csv"]

    monkeypatch.setattr(
        "polygon_etl.cli.get_extractor", lambda name, params: DummyExtractor(name, params)
    )
    monkeypatch.setattr(
        "polygon_etl.cli.get_loader", lambda name, params: DummyLoader(name, params)
    )
    monkeypatch.setattr("polygon_etl.cli.ETLPipeline", DummyPipeline)
    monkeypatch.setattr(uuid, "uuid4", lambda: SimpleNamespace(hex="fixed-trace"))
    yield captured

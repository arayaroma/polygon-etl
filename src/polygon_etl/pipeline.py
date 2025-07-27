import time, uuid
from pathlib import Path
from polygon_etl.extractors.factory import get_extractor
from polygon_etl.loaders.factory import get_loader
from polygon_etl.utils.interfaces import ExtractorParams, LoaderParams
from polygon_etl.utils.logger import logger


class ETLPipeline:
    def __init__(
        self,
        extract_params: ExtractorParams,
        load_params: LoaderParams,
        extractor=None,
        loader=None,
        trace_id: str | None = None,
    ):
        self.extract_params = extract_params
        self.load_params = load_params
        self.extractor = extractor or get_extractor("polygon", params=extract_params)
        self.loader = loader or get_loader("postgres", params=load_params)

        self.loaded: list[Path] = []
        self.trace_id = trace_id or uuid.uuid4().hex

    def run(self) -> int:
        ctx = logger.bind(
            service="polygon-etl",
            component="pipeline",
            trace_id=self.trace_id,
        )

        files_loaded = 0
        for key, path in self.extractor.extract(self.extract_params):
            span_id = uuid.uuid4().hex
            file_ctx = ctx.bind(
                span_id=span_id,
                key=key,
                path=str(path),
            )

            file_ctx.info(event="pipeline.extract.start", message=f"Processing {key}")

            t0 = time.time()
            try:
                # transform would go here if needed

                rows = self.loader.load(str(path), params=self.load_params)

                payload = {
                    "duration_ms": int((time.time() - t0) * 1000),
                }

                if isinstance(rows, int):
                    payload["rows"] = rows

                file_ctx.info(event="pipeline.load.success", **payload)
                files_loaded += 1

            except Exception:
                file_ctx.error(
                    event="pipeline.load.failure",
                    duration_ms=int((time.time() - t0) * 1000),
                    exc_info=True,
                    message="Unhandled error during load",
                )

        ctx.info(
            event="pipeline.success",
            files_loaded=files_loaded,
            message=f"Loaded {files_loaded} files",
        )
        return files_loaded

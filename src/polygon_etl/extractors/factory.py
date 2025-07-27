from polygon_etl.utils.interfaces import ExtractorParams
from .polygon import PolygonExtractor


def get_extractor(name: str, params: ExtractorParams) -> PolygonExtractor:
    if name == "polygon":
        return PolygonExtractor(workers=params.workers)

    raise ValueError(f"Unknown extractor '{name}'")

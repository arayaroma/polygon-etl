from dataclasses import dataclass
from datetime import date
import pathlib
from abc import ABC, abstractmethod
from typing import Iterator, Tuple, Literal


@dataclass(frozen=True)
class LoaderParams:
    schema: str
    table: str
    timezone: str = "UTC"


@dataclass(frozen=True)
class ExtractorParams:
    start_date: date
    end_date: date
    dest: pathlib.Path = pathlib.Path("data/raw")
    granularity: Literal["minute", "daily"] = "daily"
    dry_run: bool = False
    force: bool = False
    workers: int = 4


class AbstractExtractor(ABC):
    """
    Abstract base class for data extractors.

    Implementations should provide the `extract` method to retrieve data.
    The method should yield tuples containing a string identifier and a pathlib.Path to the extracted file.
    """

    @abstractmethod
    def extract(self, params: ExtractorParams) -> Iterator[Tuple[str, pathlib.Path]]:
        raise NotImplementedError("Subclasses must implement this method.")


class AbstractTransformer(ABC):
    """
    Abstract base class for data transformers.

    Implementations should provide the `transform` method to process raw data files
    and return the path to the transformed data file.
    """

    @abstractmethod
    def transform(self, raw_path) -> str:
        raise NotImplementedError("Subclasses must implement this method.")


class AbstractLoader(ABC):
    """
    Abstract base class for data loaders.

    Implementations should provide the `load` method to ingest processed data files
    into a database or other storage system.
    """

    @abstractmethod
    def load(self, file_path: str, params: LoaderParams) -> int:
        raise NotImplementedError("Subclasses must implement this method.")

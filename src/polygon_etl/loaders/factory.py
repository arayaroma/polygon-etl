from polygon_etl.utils.interfaces import LoaderParams
from .postgres import PostgresLoader


def get_loader(name: str, params: LoaderParams):
    if name == "postgres":
        return PostgresLoader(schema=params.schema, table=params.table)

    raise ValueError(f"Unknown loader '{name}'")

import logging, structlog, sys, uuid
from structlog.stdlib import BoundLogger, add_log_level
from structlog.processors import TimeStamper, JSONRenderer, StackInfoRenderer, format_exc_info
from structlog import make_filtering_bound_logger


def _add_ids(logger, method_name, event_dict):
    event_dict.setdefault("trace_id", uuid.uuid4().hex)
    event_dict.setdefault("run_id", event_dict.get("run_id", uuid.uuid4().hex))
    return event_dict


def setup_logging(verbose: bool = False, service: str = "polygon-etl"):
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(stream=sys.stdout, level=level, format="%(message)s")

    structlog.configure(
        processors=[
            _add_ids,
            add_log_level,
            TimeStamper(fmt="iso", utc=True, key="timestamp"),
            StackInfoRenderer(),
            format_exc_info,
            JSONRenderer(),
        ],
        wrapper_class=make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    log = structlog.get_logger(service=service)
    run_id = uuid.uuid4().hex

    return log.bind(run_id=run_id)


logger: BoundLogger = setup_logging()

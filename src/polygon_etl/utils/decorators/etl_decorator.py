import functools, sys, time, uuid
from polygon_etl.utils.logger import logger


def etl_command(name: str, component: str):
    """
    Decorator for ETL command functions to provide logging, timing, and error handling.

    Args:
        name (str): The name of the ETL command or operation.
        component (str): The component name for logging context.

    Returns:
        Callable: A decorator that wraps the target function, logging start, success, and failure events,
                  measuring execution time, and handling exceptions with appropriate logging.
    """

    def dec(func):
        @functools.wraps(func)
        def wrapper(args):
            run_id = uuid.uuid4().hex
            trace_id = run_id
            ctx = logger.bind(
                service="polygon-etl", component=component, run_id=run_id, trace_id=trace_id
            )

            start = time.time()
            ctx.info(event=f"{name}.start", **vars(args))

            try:
                result = func(args)
                dur_ms = int((time.time() - start) * 1000)
                payload = {"duration_ms": dur_ms}
                if isinstance(result, dict):
                    payload.update(result)
                ctx.info(event=f"{name}.success", **payload)
                return result
            except KeyboardInterrupt:
                ctx.warning(event=f"{name}.interrupted")
                sys.exit(1)
            except Exception:
                ctx.error(event=f"{name}.failure", exc_info=True)
                sys.exit(1)

        return wrapper

    return dec

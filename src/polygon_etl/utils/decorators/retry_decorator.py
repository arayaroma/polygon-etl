import time, random, functools
from botocore.exceptions import ClientError
from polygon_etl.utils.logger import logger


def retry_backoff(max_retries=5, base_delay=1.0, max_delay=20.0, exceptions=(ClientError,)):
    """
    Decorator that retries a function with exponential backoff and jitter upon specified exceptions.

    Args:
        max_retries (int): Maximum number of retry attempts before giving up.
        base_delay (float): Initial delay (in seconds) before the first retry.
        max_delay (float): Maximum delay (in seconds) between retries.
        exceptions (tuple): Tuple of exception classes that trigger a retry.

    Returns:
        function: Wrapped function with retry logic applied.

    Raises:
        The last exception encountered if the maximum number of retries is exceeded.
    """

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            attempt = 0
            delay = base_delay
            while True:
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    attempt += 1
                    if attempt > max_retries:
                        logger.error(
                            "retry.max_retries_exceeded",
                            func=func.__name__,
                            attempt=attempt,
                            error=str(e),
                        )
                        raise
                    jitter = random.uniform(0, delay)
                    sleep = min(delay + jitter, max_delay)
                    logger.warning(
                        "retry.attempt_failed",
                        func=func.__name__,
                        attempt=attempt,
                        next_delay=sleep,
                        error=str(e),
                    )
                    time.sleep(sleep)
                    delay = min(delay * 2, max_delay)  # exponential backoff with cap

        return wrapper

    return decorator

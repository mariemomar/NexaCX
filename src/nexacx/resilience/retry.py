import logging
import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

logger = logging.getLogger("uvicorn.error")

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


def is_retryable_provider_error(exc: BaseException) -> bool:
    """Retry network timeouts/drops and transient 429/5xx HTTP errors only."""
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError, TimeoutError, ConnectionError)):
        return True

    # Works for httpx.HTTPStatusError as well as OpenAI/Groq/Cohere APIStatusError
    status_code = getattr(exc, "status_code", None)
    if status_code is None and getattr(exc, "response", None) is not None:
        status_code = getattr(exc.response, "status_code", None)

    return status_code in RETRYABLE_STATUS_CODES


def provider_retry(max_attempts: int = 4, min_wait: float = 1.0, max_wait: float = 20.0):
    return retry(
        reraise=True,
        stop=stop_after_attempt(max_attempts),
        wait=wait_random_exponential(multiplier=1, min=min_wait, max=max_wait),
        retry=retry_if_exception(is_retryable_provider_error),
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
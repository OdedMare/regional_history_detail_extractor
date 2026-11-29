"""Retry transient model-server failures with geometric, fully jittered backoff.

A busy vLLM or Ollama queues rather than rejects, so a flat short pause hits
the same queue again; jitter keeps parallel batch workers from retrying in
lockstep. A read timeout is not retried: the call already waited a full
ceiling. `BadRequestError` is never retried here -- that is the ladder's job.
"""

import random
import time

from openai import (
    APIConnectionError, APITimeoutError, InternalServerError, RateLimitError,
)

_ATTEMPTS = 3
_BASE_DELAY = 0.5
_MAX_DELAY = 8.0
_TRANSIENT = (RateLimitError, APIConnectionError, InternalServerError)


def create_with_retry(client, model: str, kwargs: dict):
    for attempt in range(_ATTEMPTS):
        try:
            return client.chat.completions.create(model=model, **kwargs)
        except APITimeoutError:
            raise
        except _TRANSIENT as exc:
            if attempt == _ATTEMPTS - 1:
                raise
            time.sleep(_delay(exc, attempt))


def _delay(exc, attempt: int) -> float:
    retry_after = _retry_after(exc)
    if retry_after is not None:
        return min(retry_after, _MAX_DELAY)
    return random.uniform(0, min(_MAX_DELAY, _BASE_DELAY * (2 ** attempt)))


def _retry_after(exc):
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None) or {}
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        return None

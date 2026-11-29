"""OpenAI-compatible JSON-mode client (ported from PakashAgent).

- no API key required when a custom base_url is set (a placeholder is sent)
- the model server's TLS certificate is not verified (internal certificates)
- the degradation ladder, starting from the rung that last answered
- one retry with the parse error appended before giving up
- logs counts and timings only -- never the prompt or the reply
"""

import json
import logging
import threading
import time

import httpx
from openai import OpenAI

from app.config import Settings
from app.dal.llm import ladder
from app.dal.llm.json_parser import extract_json
from app.errors import ModelError

_MAX_JSON_ATTEMPTS = 2
_LOCAL_SERVER_KEY_PLACEHOLDER = "null"
_CONNECT_TIMEOUT_SECONDS = 30.0
_NOT_JSON = "The response was not valid JSON. Return only one JSON object."
_NO_CONTENT = (
    "The response had no content. Do not call functions: write the answer as "
    "one JSON object in the message content."
)

_log = logging.getLogger("rhx.llm")


class OpenAIJsonClient:
    """`complete_json(system, user, schema)` is the method that matters."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._client = None
        self._lock = threading.Lock()
        # (model, schema) -> the ladder rung that last answered. A server that
        # refuses `json_schema` refuses it every time; without this each call
        # pays that 400 round-trip again before stepping down.
        self._first_rungs = {}

    def complete_json(self, system: str, user: str, schema=None, meta=None) -> dict:
        """The reply as a dict. `meta`, when given, is filled with how the
        call went: model, rung, attempts, tokens, seconds, and the model's
        own reasoning if the server returned it (for the UI's trace)."""
        settings = self._settings
        started = time.monotonic()
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        rung_key = (settings.llm_model, json.dumps(schema, sort_keys=True))
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
        last_error = "unknown"
        for attempt in range(_MAX_JSON_ATTEMPTS):
            rungs = ladder.attempts(
                messages, schema, settings.llm_reasoning_effort, settings.llm_model,
            )
            content, current, rung, reasoning = ladder.complete(
                self._get_client(), settings.llm_model, rungs,
                self._first_rungs.get(rung_key, 0),
            )
            self._first_rungs[rung_key] = rung
            for key in usage:
                usage[key] += current.get(key, 0)
            try:
                result = extract_json(content)
            except json.JSONDecodeError as exc:
                last_error = str(exc) if content else "empty reply"
                messages = messages + [
                    {"role": "assistant", "content": content},
                    {"role": "user", "content": _NOT_JSON if content else _NO_CONTENT},
                ]
                continue
            self._log(usage, started, attempt, rung)
            if meta is not None:
                meta.update(
                    model=settings.llm_model, rung=ladder.rung_name(rungs[rung]),
                    attempts=attempt + 1, seconds=round(time.monotonic() - started, 2),
                    reasoning_content=reasoning, **usage,
                )
            return result
        self._log(usage, started, _MAX_JSON_ATTEMPTS - 1, -1, failed=True)
        raise ModelError("המודל החזיר JSON לא תקין פעמיים: " + last_error)

    def _get_client(self) -> OpenAI:
        """One client (and connection pool) for the life of the process."""
        if self._client is None:
            with self._lock:
                if self._client is None:
                    self._client = self._build_client()
        return self._client

    def _build_client(self) -> OpenAI:
        settings = self._settings
        if not settings.openai_api_key and not settings.llm_base_url:
            raise ModelError("לא הוגדר מפתח API או שרת תואם OpenAI")
        read = settings.llm_timeout_seconds if settings.llm_timeout_seconds > 0 else None
        timeout = httpx.Timeout(read, connect=_CONNECT_TIMEOUT_SECONDS)
        return OpenAI(
            api_key=settings.openai_api_key or _LOCAL_SERVER_KEY_PLACEHOLDER,
            base_url=settings.llm_base_url or None,
            timeout=timeout,
            # Retrying is `retry.py`'s job; the SDK's own silent retries would
            # multiply every read ceiling by three.
            max_retries=0,
            http_client=httpx.Client(verify=False, timeout=timeout),
        )

    def _log(self, usage, started, attempt, rung, failed=False):
        _log.info(
            "llm%s model=%s rung=%s prompt=%s completion=%s retries=%s %.2fs",
            " FAILED" if failed else "", self._settings.llm_model, rung,
            usage["prompt_tokens"], usage["completion_tokens"], attempt,
            time.monotonic() - started,
        )

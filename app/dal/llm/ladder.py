"""The degradation ladder for OpenAI-compatible servers.

schema -> JSON mode -> plain -> plain with the system prompt merged into the
user turn (some local deployments reject a system role). Only a
`BadRequestError` advances it; a context overflow does not, since no rung can
shorten a prompt. Adding a rung means adding it to `attempts`.
"""

import logging
from typing import List, Optional, Tuple

from openai import APITimeoutError, BadRequestError

from app.dal.llm.retry import create_with_retry
from app.errors import ModelError

_log = logging.getLogger("rhx.llm")

_CONTEXT_OVERFLOW_MARKERS = (
    "context length", "context window", "maximum context", "too long",
    "reduce the length", "n_ctx",
)
_TIMED_OUT = "המודל לא ענה בתוך מגבלת הזמן (RHX_LLM_TIMEOUT_SECONDS)."
_TOO_LONG = "הדיווח ארוך מדי לחלון ההקשר של המודל."


def attempts(messages, schema: Optional[dict], reasoning_effort: str = "",
             model_id: str = "") -> List[dict]:
    """The ladder, in order."""
    rungs = []
    if schema is not None:
        rungs.append({"messages": messages, "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "extraction", "schema": schema},
        }})
    rungs.extend([
        {"messages": messages, "response_format": {"type": "json_object"}},
        {"messages": messages},
        {"messages": merge_system_into_user(messages)},
    ])
    extras = _reasoning(model_id, reasoning_effort)
    return [dict(kwargs, **extras) for kwargs in rungs] if extras else rungs


def complete(client, model: str, rungs: List[dict],
             first_rung: int = 0) -> Tuple[str, dict, int, Optional[str]]:
    """`(content, usage, rung, reasoning)` from the first rung the server
    accepts. `reasoning` is the model's own thinking when the server returns
    it (vLLM `reasoning_content`, Ollama `reasoning`), else None."""
    last = None
    first_rung = min(max(first_rung, 0), len(rungs) - 1)
    for rung, kwargs in enumerate(rungs[first_rung:], first_rung):
        try:
            response = create_with_retry(client, model, kwargs)
        except BadRequestError as exc:
            if any(m in str(exc).lower() for m in _CONTEXT_OVERFLOW_MARKERS):
                raise ModelError(_TOO_LONG) from exc
            last = exc
            continue
        except APITimeoutError as exc:
            raise ModelError(_TIMED_OUT) from exc
        except Exception as exc:
            _log.warning("model call failed: %s", exc)
            raise ModelError("שגיאת מודל: %s" % exc) from exc
        content, usage = response_data(response)
        return content, usage, rung, reasoning_of(response)
    raise ModelError("שגיאת מודל: %s" % last)


def response_data(response):
    """`(content, usage)`; an empty reply is returned, not raised, so the
    caller's parse retry handles it and its tokens are still counted."""
    content = response.choices[0].message.content or ""
    usage = response.usage
    return content, {
        "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
        "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
        "total_tokens": getattr(usage, "total_tokens", 0) or 0,
    }


def reasoning_of(response) -> Optional[str]:
    message = response.choices[0].message
    for name in ("reasoning_content", "reasoning"):
        value = getattr(message, name, None)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def rung_name(kwargs: dict) -> str:
    """json_schema / json_object / plain / merged -- for the trace."""
    response_format = kwargs.get("response_format")
    if response_format:
        return response_format["type"]
    messages = kwargs.get("messages") or []
    return "plain" if messages and messages[0]["role"] == "system" else "merged"


def merge_system_into_user(messages):
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    rest = [dict(m) for m in messages if m["role"] != "system"]
    if system and rest and rest[0]["role"] == "user":
        rest[0]["content"] = system + "\n\n" + rest[0]["content"]
    return rest


def _reasoning(model_id: str, effort: str) -> dict:
    """gpt-oss/o-series take `reasoning_effort`; Qwen3 takes enable_thinking."""
    if not effort:
        return {}
    if "qwen" in (model_id or "").lower():
        return {"extra_body": {"chat_template_kwargs": {
            "enable_thinking": effort not in ("off", "low")}}}
    return {"reasoning_effort": "low" if effort == "off" else effort}

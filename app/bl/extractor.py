"""One report in, one JSON result out.

The model reads the Hebrew (`prompts/extract.md`) and explains itself in
`reasoning`; code decides what to believe of it:

- time: `time_resolver.py` checks the model's value against `insert_time`
  and falls back to an explicit clock in the text, then to `insert_time`.
- coordinates: `coordinate_selection.py` scans the text regardless of the
  model, and keeps a model coordinate only if its digits are in the report.

With `trace=True` the result also carries how it was reached: the prompt,
the model call, and each decision step (`trace`, for the UI). The trace is
never stored.
"""

from datetime import datetime
from importlib import resources
from typing import Optional

from app.bl import coordinate_selection
from app.bl import coordinates as coords
from app.bl.time_resolver import PRECISIONS, TimeResolver

_HEBREW_WEEKDAYS = ("שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון")

_COORDINATE = {
    "type": "object",
    "properties": {
        "raw": {"type": "string"},
        "system": {"type": "string", "enum": ["grid", "utm", "itm", "geo"]},
        "zone": {"type": ["integer", "null"]},
        "easting": {"type": ["string", "null"]},
        "northing": {"type": ["string", "null"]},
        "lat": {"type": ["string", "null"]},
        "lon": {"type": ["string", "null"]},
    },
    "required": ["raw", "system", "zone", "easting", "northing", "lat", "lon"],
    "additionalProperties": False,
}

SCHEMA = {
    "type": "object",
    "properties": {
        # First, so the model reasons before it commits to the answer.
        "reasoning": {"type": "string"},
        "event_time": {"type": ["string", "null"]},
        "time_expression": {"type": ["string", "null"]},
        "precision": {"type": "string", "enum": list(PRECISIONS)},
        "coordinates": {"type": "array", "items": _COORDINATE},
        "location_text": {"type": ["string", "null"]},
    },
    "required": ["reasoning", "event_time", "time_expression", "precision",
                 "coordinates", "location_text"],
    "additionalProperties": False,
}


def load_prompt(name: str = "extract") -> str:
    return resources.files("app.bl.prompts").joinpath(name + ".md").read_text("utf-8")


class DetailExtractor:
    def __init__(self, llm, time_resolver: TimeResolver, timezone: str = "Asia/Jerusalem"):
        self._llm = llm
        self._times = time_resolver
        self._timezone = timezone
        self._system = load_prompt()

    def extract(self, content: str, insert_time: Optional[datetime], trace: bool = False) -> dict:
        """The result for one report. Raises `ModelError` if the model fails."""
        content = content or ""
        user_turn = self._user_turn(content, insert_time)
        meta: dict = {}
        reply = self._llm.complete_json(self._system, user_turn, SCHEMA, meta=meta)
        time = self._times.resolve(reply, content, insert_time)
        found, coordinate_warnings, coordinate_steps = coordinate_selection.select(
            content, reply.get("coordinates"))
        result = {
            "content": content,
            "insert_time": _iso(insert_time),
            "event_time": _iso(time.value),
            "time": time.as_dict(),
            "location": {
                "coordinates": [c.as_dict() for c in found],
                "geo_wkt": coords.to_wkt(found),
                "location_text": _text(reply.get("location_text")),
            },
            "reasoning": _text(reply.get("reasoning")),
            "warnings": time.warnings + coordinate_warnings,
        }
        if trace:
            result["trace"] = {
                "anchor": self._anchor_line(insert_time),
                "system_prompt": self._system,
                "user_turn": user_turn,
                "model": {**_model_meta(meta), "reply": reply},
                "time_steps": time.steps,
                "coordinate_steps": coordinate_steps,
            }
        return result

    def _anchor_line(self, insert_time: Optional[datetime]) -> str:
        if insert_time is None:
            return "insert_time: לא ידוע"
        return "insert_time: %s (יום %s), %s" % (
            insert_time.isoformat(timespec="minutes"),
            _HEBREW_WEEKDAYS[insert_time.weekday()], self._timezone,
        )

    def _user_turn(self, content: str, insert_time: Optional[datetime]) -> str:
        return '%s\n\nהדיווח:\n"""\n%s\n"""' % (self._anchor_line(insert_time), content.strip())


def _model_meta(meta: dict) -> dict:
    """The client's report of the call, with defaults for a client that
    filled nothing (a fake in tests, or a future client)."""
    return {
        "model": meta.get("model", ""), "rung": meta.get("rung", ""),
        "attempts": meta.get("attempts", 1), "seconds": meta.get("seconds", 0.0),
        "prompt_tokens": meta.get("prompt_tokens", 0),
        "completion_tokens": meta.get("completion_tokens", 0),
        "reasoning_content": meta.get("reasoning_content"),
    }


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat(timespec="minutes") if value else None


def _text(value) -> Optional[str]:
    text = str(value).strip() if value is not None else ""
    return text if text and text.lower() != "null" else None

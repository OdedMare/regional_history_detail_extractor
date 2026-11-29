"""One report in, one JSON result out.

The model reads the Hebrew (`prompts/extract.md`); code decides what to
believe of it:

- time: `time_resolver.py` checks the model's value against `insert_time`
  and falls back to an explicit clock in the text, then to `insert_time`.
- coordinates: the text is scanned by `coordinates.py` regardless of the
  model, and each string the model returns is parsed by the same code and
  kept only if its digits are in the report. The union is the result.
"""

from datetime import datetime
from importlib import resources
from typing import List, Optional

from app.bl import coordinates as coords
from app.bl.time_resolver import PRECISIONS, TimeResolver

_HEBREW_WEEKDAYS = ("שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון")

SCHEMA = {
    "type": "object",
    "properties": {
        "event_time": {"type": ["string", "null"]},
        "time_expression": {"type": ["string", "null"]},
        "precision": {"type": "string", "enum": list(PRECISIONS)},
        "coordinates": {"type": "array", "items": {"type": "string"}},
        "location_text": {"type": ["string", "null"]},
    },
    "required": ["event_time", "time_expression", "precision", "coordinates", "location_text"],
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

    def extract(self, content: str, insert_time: Optional[datetime]) -> dict:
        """The result for one report. Raises `ModelError` if the model fails."""
        content = content or ""
        reply = self._llm.complete_json(self._system, self._user_turn(content, insert_time), SCHEMA)
        warnings: List[str] = []
        time = self._times.resolve(reply, content, insert_time)
        warnings.extend(time.warnings)
        found = self._coordinates(content, reply.get("coordinates"), warnings)
        return {
            "content": content,
            "insert_time": _iso(insert_time),
            "event_time": _iso(time.value),
            "time": time.as_dict(),
            "location": {
                "coordinates": [c.as_dict() for c in found],
                "geo_wkt": coords.to_wkt(found),
                "location_text": _text(reply.get("location_text")),
            },
            "warnings": warnings,
        }

    def _user_turn(self, content: str, insert_time: Optional[datetime]) -> str:
        if insert_time is None:
            anchor = "insert_time: לא ידוע"
        else:
            anchor = "insert_time: %s (יום %s), %s" % (
                insert_time.isoformat(timespec="minutes"),
                _HEBREW_WEEKDAYS[insert_time.weekday()], self._timezone,
            )
        return '%s\n\nהדיווח:\n"""\n%s\n"""' % (anchor, content.strip())

    @staticmethod
    def _coordinates(content: str, from_model, warnings: List[str]) -> List[coords.Coordinate]:
        found = coords.find_coordinates(content)
        for raw in from_model if isinstance(from_model, list) else []:
            for coordinate in coords.find_coordinates(str(raw)):
                if coords.digits_in(content, coordinate):
                    found.append(coordinate)
                else:
                    warnings.append("model coordinate %r is not in the report; dropped" % str(raw))
            if not coords.find_coordinates(str(raw)):
                warnings.append("model coordinate %r is not a recognised grid; dropped" % str(raw))
        found = coords.dedupe(found)
        for coordinate in found:
            warnings.extend("%s: %s" % (coordinate.raw, w) for w in coordinate.warnings)
        return found


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat(timespec="minutes") if value else None


def _text(value) -> Optional[str]:
    text = str(value).strip() if value is not None else ""
    return text if text and text.lower() != "null" else None

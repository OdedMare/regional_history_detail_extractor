"""The event time, from what the model read -- checked here, not trusted.

The model resolves the Hebrew ("אמש", "בשעות הבוקר", "לפני כשעה", "בשעה
2030", "23.01") against the report's `insert_time`, the anchor. This module
decides whether to believe it:

1. The model's value, if it parses and falls inside the anchor's window
   (`max_lookback_days` before, `max_lookahead_hours` after).
2. Otherwise an explicit "בשעה HH:MM" in the text, on the anchor's day
   (the day before when that would be after the anchor).
3. Otherwise the anchor itself, marked `source: "insert_time"` -- a report
   is usually written right after what it reports.

Times are naive local times in `Settings.timezone`, as the table stores them.
"""

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional
from zoneinfo import ZoneInfo

_PRECISION_HE = {"minute": "דקה", "hour": "שעה", "part_of_day": "חלק מהיום",
                 "day": "יום", "unknown": "לא ידוע"}
PRECISIONS = ("minute", "hour", "part_of_day", "day", "unknown")
# "בשעה 2030" / "בשעה 20:30" / a bare "20:30" (the colon required: a bare
# "ב-1500" is as often metres as a time).
_CLOCK = re.compile(
    r"(?:(?:בשעה|בשעות|שעה)\s*(\d{1,2})[:.]?(\d{2})|(?<![\d.:])(\d{1,2}):(\d{2}))(?![\d:])"
)
_FORMATS = ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M", "%Y-%m-%d")


@dataclass
class TimeResult:
    value: Optional[datetime]
    source: str  # "text" | "text_clock" | "insert_time" | "none"
    expression: Optional[str] = None
    precision: str = "unknown"
    warnings: List[str] = field(default_factory=list)
    steps: List[str] = field(default_factory=list)
    """How the value was decided, in Hebrew, for the UI's trace. Not stored."""

    def as_dict(self) -> dict:
        data = asdict(self)
        data.pop("steps")
        data["value"] = _iso(self.value)
        return data


class TimeResolver:
    def __init__(self, timezone: str = "Asia/Jerusalem", lookback_days: int = 14,
                 lookahead_hours: int = 24):
        self._zone = ZoneInfo(timezone)
        self._lookback = timedelta(days=lookback_days)
        self._lookahead = timedelta(hours=lookahead_hours)

    def resolve(self, model_reply: dict, content: str, anchor: Optional[datetime]) -> TimeResult:
        warnings: List[str] = []
        expression = _text(model_reply.get("time_expression"))
        precision = model_reply.get("precision")
        precision = precision if precision in PRECISIONS else "unknown"
        steps = [self._model_step(model_reply, expression, precision)]
        value = self._parse(model_reply.get("event_time"), warnings)
        if value is None and _text(model_reply.get("event_time")) is not None:
            steps.append("✗ הערך של המודל אינו זמן תקין (ISO 8601), ולכן נדחה")
        if value is not None and anchor is not None:
            low, high = anchor - self._lookback, anchor + self._lookahead
            if self._in_window(value, anchor):
                steps.append("✓ %s בתוך החלון הסביר סביב זמן הקליטה (%s עד %s)"
                             % (_iso(value), _iso(low), _iso(high)))
            else:
                warnings.append("model time %s is outside the window around insert_time; "
                                "ignored" % _iso(value))
                steps.append("✗ %s מחוץ לחלון הסביר (%s עד %s), ולכן נדחה"
                             % (_iso(value), _iso(low), _iso(high)))
                value = None
        if value is not None:
            if len(str(model_reply.get("event_time")).strip()) == 10 and precision == "unknown":
                precision = "day"
            steps.append("← זמן האירוע: %s, לפי קריאת המודל" % _iso(value))
            return TimeResult(value, "text", expression, precision, warnings, steps)
        return self._fallback(content, anchor, expression, warnings, steps)

    def _fallback(self, content, anchor, expression, warnings, steps) -> TimeResult:
        clock = self._clock(content, anchor)
        if clock is not None:
            steps.append('נמצאה בטקסט שעה מפורשת "%s" ← %s' % (clock[1], _iso(clock[0])))
            return TimeResult(clock[0], "text_clock", clock[1], "minute", warnings, steps)
        steps.append('לא נמצאה בטקסט שעה מפורשת ("בשעה HH:MM")')
        if anchor is not None:
            steps.append("← אין זמן שאפשר לסמוך עליו בדיווח, ולכן נלקח זמן הקליטה %s" % _iso(anchor))
            return TimeResult(anchor, "insert_time", expression, "unknown", warnings, steps)
        steps.append("← אין זמן בדיווח ואין זמן קליטה, ולכן אין זמן אירוע")
        return TimeResult(None, "none", expression, "unknown", warnings, steps)

    @staticmethod
    def _model_step(reply: dict, expression, precision) -> str:
        raw = _text(reply.get("event_time"))
        if raw is None:
            return "המודל לא מצא בדיווח זמן אירוע"
        said = "המודל קרא את הזמן %s" % raw
        if expression:
            said += ' מתוך "%s"' % expression
        return said + " (דיוק: %s)" % _PRECISION_HE.get(precision, precision)

    def _parse(self, raw, warnings: List[str]) -> Optional[datetime]:
        text = _text(raw)
        if text is None:
            return None
        try:
            value = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            value = _strptime(text)
        if value is None:
            warnings.append("model time %r is not ISO 8601; ignored" % text)
            return None
        if value.tzinfo is not None:
            value = value.astimezone(self._zone).replace(tzinfo=None)
        return value.replace(second=0, microsecond=0)

    def _in_window(self, value: datetime, anchor: datetime) -> bool:
        return anchor - self._lookback <= value <= anchor + self._lookahead

    def _clock(self, content: str, anchor: Optional[datetime]):
        if anchor is None:
            return None
        for match in _CLOCK.finditer(content or ""):
            hour = int(match.group(1) or match.group(3))
            minute = int(match.group(2) or match.group(4))
            if hour > 23 or minute > 59:
                continue
            value = anchor.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if value > anchor + timedelta(hours=1):
                value -= timedelta(days=1)
            return value, match.group(0).strip()
        return None


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat(timespec="minutes") if value else None


def _text(value) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text if text and text.lower() not in ("null", "none") else None


def _strptime(text: str) -> Optional[datetime]:
    for fmt in _FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None

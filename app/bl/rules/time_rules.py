"""The event time without a model -- or why the model is needed.

The rules settle two cases, which are most reports:

| In the report | Event time |
|---|---|
| No time words at all | `insert_time` (`source: "insert_time"`) |
| Exactly one distinct clock, nothing else | that clock on the anchor's day (`source: "text_clock"`) |

Everything else escalates: a relative or part-of-day expression, a date, a
weekday, a clock in words, several clocks. `TIME_WORDS` is deliberately
wide: a false alarm costs one model call, a miss writes `insert_time` for
an event that happened at another time.
"""

import re
from datetime import datetime
from typing import List, Optional

from app.bl.clock import find_clocks, on_anchor_day
from app.bl.rules.escalation import Escalation
from app.bl.time_resolver import TimeResult

_WEEKDAY = r"(?:ראשון|שני|שלישי|רביעי|חמישי|שישי|שבת)"
_AMOUNT = r"(?:כ-?)?(?:\d+|כמה|מספר|חצי|רבע|שעה|שעתיים|יום|יומיים|דקה|דקות|שבוע|שבועיים)"
_HOUR_WORD = r"(?:אחת|שתיים|שתים|שלוש|ארבע|חמש|שש|שבע|שמונה|תשע|עשר|אחת עשרה|שתים עשרה)"
TIME_WORDS = re.compile(
    r"אמש|הלילה|הבוקר|הערב|היום|אתמול|שלשום|מחר|השבוע|בסופ\"?ש|במוצ\"?ש|מוצאי שבת"
    r"|לפני\s+" + _AMOUNT +
    r"|במשך\s+" + _AMOUNT +
    r"|בשעות\s+ה|בבוקר|בצהריים|בצהרים|אחה\"?צ|אחר הצהריים|בערב|בלילה|לפנות\s+(?:בוקר|ערב)"
    r"|ביום\s+" + _WEEKDAY + r"|בשבת|ביום\s+ה-?\d"
    r"|בשעה\s+" + _HOUR_WORD +
    r"|(?<![\d.:/])\d{1,2}[./]\d{1,2}(?:[./]\d{2,4})?(?![\d:])"
    r"|\d{1,2}\s+ב?(?:ינואר|פברואר|מרץ|אפריל|מאי|יוני|יולי|אוגוסט|ספטמבר|אוקטובר|נובמבר|דצמבר)"
)


def escalations(content: str) -> List[Escalation]:
    """What in the text the rules will not resolve, as reasons."""
    reasons = [Escalation("relative_time", m.group(0).strip())
               for m in TIME_WORDS.finditer(content or "") if _is_time_word(m.group(0))]
    distinct = {(c.hour, c.minute) for c in find_clocks(content)}
    if len(distinct) > 1:
        reasons.append(Escalation("several_clocks", ", ".join(c.text for c in find_clocks(content))))
    return reasons


def resolve(content: str, anchor: Optional[datetime]) -> TimeResult:
    """The time when `escalations(content)` found nothing."""
    clocks = find_clocks(content)
    if clocks and anchor is not None:
        value = on_anchor_day(clocks[0], anchor)
        steps = ['נמצאה שעה מפורשת אחת בטקסט: "%s"' % clocks[0].text,
                 "← זמן האירוע: %s (ביום הקליטה, או ביום שלפניו אם השעה מאוחרת מהקליטה)"
                 % value.isoformat(timespec="minutes")]
        return TimeResult(value, "text_clock", clocks[0].text, "minute", [], steps)
    if anchor is not None:
        steps = ["אין בדיווח שעה או ביטוי זמן",
                 "← זמן האירוע הוא זמן הקליטה %s" % anchor.isoformat(timespec="minutes")]
        return TimeResult(anchor, "insert_time", None, "unknown", [], steps)
    return TimeResult(None, "none", None, "unknown", [], ["אין זמן בדיווח ואין זמן קליטה"])


def _is_time_word(text: str) -> bool:
    """A d.m date must be a real day and month; "32.47" is not 32 of month 47."""
    match = re.fullmatch(r"(\d{1,2})[./](\d{1,2})(?:[./]\d{2,4})?", text.strip())
    if not match:
        return True
    day, month = int(match.group(1)), int(match.group(2))
    return 1 <= day <= 31 and 1 <= month <= 12

"""The event time without a model -- or why the model is needed.

The rules settle two cases, which are most reports:

| In the report | Event time |
|---|---|
| No time words at all | `insert_time` (`source: "insert_time"`) |
| Exactly one distinct clock, nothing else | that clock on the anchor's day (`source: "text_clock"`) |
| One stated date and one clock, nothing else (R19) | that clock on that date (`source: "text_clock"`) |

A stated date is a d/m date with a year ("21/9/23", "01.10.23") or right
after the word תאריך ("תאריך זיהוי - 6/10"): the field of a report form.
A bare "6/10" may be a fraction or a score, so it still escalates. The date
and clock must fall in the window around the anchor, or the report escalates.

Everything else escalates: a relative or part-of-day expression, a date, a
weekday, a clock in words, several clocks. `TIME_WORDS` is deliberately
wide: a false alarm costs one model call, a miss writes `insert_time` for
an event that happened at another time.
"""

import re
from datetime import date, datetime, timedelta
from typing import List, Optional, Tuple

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


_STATED_DATE = re.compile(
    r"(?:(תאריך)[^\d\n]{0,20})?(?<![\d.:/])(\d{1,2})[./](\d{1,2})(?:[./](\d{4}|\d{2}))?(?![\d:./])")
LOOKBACK = timedelta(days=14)
LOOKAHEAD = timedelta(hours=24)


def escalations(content: str, anchor: Optional[datetime] = None) -> List[Escalation]:
    """What in the text the rules will not resolve, as reasons."""
    stated = stated_date(content, anchor)
    reasons = [Escalation("relative_time", m.group(0).strip())
               for m in TIME_WORDS.finditer(content or "")
               if _is_time_word(m.group(0)) and not (stated and m.group(0).strip() == stated[1])]
    distinct = {(c.hour, c.minute) for c in find_clocks(content)}
    if len(distinct) > 1:
        reasons.append(Escalation("several_clocks", ", ".join(c.text for c in find_clocks(content))))
    return reasons


def stated_date(content: str, anchor: Optional[datetime]) -> Optional[Tuple[datetime, str]]:
    """The one stated date (R19) with the report's one clock, if both are
    unambiguous and in the window around the anchor: (value, date text)."""
    clocks = {(c.hour, c.minute) for c in find_clocks(content)}
    dates = {}
    for match in _STATED_DATE.finditer(content or ""):
        label, day, month, year = match.groups()
        if year is None and label is None:
            continue
        found = _calendar_date(int(day), int(month), year, anchor) if anchor else None
        if found is None:
            return None
        dates[found] = match.group(0)[match.start(2) - match.start():].strip()
    if len(dates) != 1 or len(clocks) != 1:
        return None
    (day_value, text), = dates.items()
    hour, minute = clocks.pop()
    value = datetime(day_value.year, day_value.month, day_value.day, hour, minute)
    return (value, text) if anchor - LOOKBACK <= value <= anchor + LOOKAHEAD else None


def resolve(content: str, anchor: Optional[datetime]) -> TimeResult:
    """The time when `escalations(content, anchor)` found nothing."""
    stated = stated_date(content, anchor)
    if stated is not None:
        clock = find_clocks(content)[0].text
        steps = ['נמצא תאריך מפורש "%s" ושעה מפורשת אחת "%s"' % (stated[1], clock),
                 "← זמן האירוע: %s (בתוך החלון סביב זמן הקליטה)"
                 % stated[0].isoformat(timespec="minutes")]
        return TimeResult(stated[0], "text_clock", "%s %s" % (stated[1], clock),
                          "minute", [], steps)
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


def _calendar_date(day: int, month: int, year: Optional[str], anchor: datetime) -> Optional[date]:
    """d/m[/y] as a real date; no year is the anchor's year, or the year
    before when that would be after the anchor."""
    full = int(year) + (2000 if year and len(year) == 2 else 0) if year else anchor.year
    try:
        value = date(full, month, day)
    except ValueError:
        return None
    if year is None and value > anchor.date() + timedelta(days=1):
        value = value.replace(year=full - 1) if not (month == 2 and day == 29) else None
    return value


def _is_time_word(text: str) -> bool:
    """A d.m date must be a real day and month; "32.47" is not 32 of month 47."""
    match = re.fullmatch(r"(\d{1,2})[./](\d{1,2})(?:[./]\d{2,4})?", text.strip())
    if not match:
        return True
    day, month = int(match.group(1)), int(match.group(2))
    return 1 <= day <= 31 and 1 <= month <= 12

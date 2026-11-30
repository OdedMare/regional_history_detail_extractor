"""Explicit clock times in a report: "בשעה 20:30", "בשעה 2030", "20:30".

Shared by the rules path (`time_rules.py`) and the model path's fallback
(`time_resolver.py`), so both read a clock the same way. A bare "ב-1500"
is not a clock: it is metres as often as a time, so a clock needs
בשעה/בשעות/שעה or a colon.
"""

import re
from datetime import datetime, timedelta
from typing import List, NamedTuple

CLOCK = re.compile(
    r"(?:(?:בשעה|בשעות|שעה)\s*(\d{1,2})[:.]?(\d{2})|(?<![\d.:])(\d{1,2}):(\d{2}))(?![\d:])"
)
# A clock later than the anchor by more than this is read as the day before.
_LATE_TOLERANCE = timedelta(hours=1)


class Clock(NamedTuple):
    hour: int
    minute: int
    text: str
    start: int


def find_clocks(content: str) -> List[Clock]:
    """Every valid clock in the text, in order."""
    clocks = []
    for match in CLOCK.finditer(content or ""):
        hour = int(match.group(1) or match.group(3))
        minute = int(match.group(2) or match.group(4))
        if hour <= 23 and minute <= 59:
            clocks.append(Clock(hour, minute, match.group(0).strip(), match.start()))
    return clocks


def on_anchor_day(clock: Clock, anchor: datetime) -> datetime:
    """The clock on the anchor's day, or the day before if that would be
    after the anchor (a report written at 00:10 about "בשעה 23:50")."""
    value = anchor.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
    if value > anchor + _LATE_TOLERANCE:
        value -= timedelta(days=1)
    return value

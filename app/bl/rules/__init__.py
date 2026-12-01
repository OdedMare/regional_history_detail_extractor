"""The cheap path: time and coordinates without a model, and when that is
not enough (R18).

| Module | Owns |
|---|---|
| `../clock.py` | Explicit clocks ("בשעה 20:30"), shared with `time_resolver.py` |
| `time_rules.py` | The time when there is none, exactly one clock, or a stated date with one clock (R19); `TIME_WORDS`, what escalates |
| `coordinate_hints.py` | Coordinate-like text the scan did not explain |
| `escalation.py` | `Escalation(code, evidence)`: one reason for the model |

`run(content, anchor)` returns what the rules found and the reasons, if
any, that the model is needed. It never calls the model; the extractor
decides what to do with the reasons.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from app.bl import coordinate_selection
from app.bl.coordinates import Coordinate
from app.bl.rules import coordinate_hints, time_rules
from app.bl.rules.escalation import CODES, Escalation
from app.bl.time_resolver import TimeResult


@dataclass
class RulesResult:
    time: TimeResult
    coordinates: List[Coordinate]
    coordinate_warnings: List[str]
    coordinate_steps: List[dict]
    escalations: List[Escalation] = field(default_factory=list)


def run(content: str, anchor: Optional[datetime]) -> RulesResult:
    content = content or ""
    found, warnings, steps = coordinate_selection.select(content, None)
    reasons = time_rules.escalations(content, anchor) + coordinate_hints.escalations(content, found)
    return RulesResult(time_rules.resolve(content, anchor), found, warnings, steps, reasons)


__all__ = ["CODES", "Escalation", "RulesResult", "run"]

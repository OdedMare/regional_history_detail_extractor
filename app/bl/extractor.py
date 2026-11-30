"""One report in, one JSON result out -- rules first, the model when needed (R18).

| `mode` | What runs |
|---|---|
| `auto` (default) | The rules (`rules/`). If they find something they cannot settle -- a relative time, several clocks, coordinate-like text the scan did not read -- the model runs, with the reasons recorded |
| `rules` | The rules only. A report that needs the model is returned with `needs_model: true` and is not written |
| `model` | The model always, as before R18 |

On the model path the model reads the Hebrew (`prompts/extract.md`) and
code decides what to believe: `time_resolver.py` checks its time,
`coordinate_selection.py` scans the text regardless and verifies every
coordinate the model returns.

Every result says `method` ("rules" / "model") and `escalated_because`.
With `trace=True` it also carries how it was reached (never stored).
"""

from datetime import datetime
from typing import List, Optional

from app.bl import coordinate_selection, rules
from app.bl import coordinates as coords
from app.bl.model_schema import SCHEMA, load_prompt
from app.bl.rules import Escalation
from app.bl.time_resolver import TimeResolver, TimeResult

MODES = ("auto", "rules", "model")
_HEBREW_WEEKDAYS = ("שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון")
_REASON_HE = {
    "relative_time": "ביטוי זמן שהחוקים לא מפענחים",
    "several_clocks": "כמה שעות שונות",
    "coordinate_hint": "משהו שנראה כמו נ\"צ ולא פוענח",
    "ambiguous_coordinate": "נ\"צ עם יותר מקריאה אחת אפשרית",
    "forced": "התבקש מודל (mode=model)",
}


class DetailExtractor:
    def __init__(self, llm, time_resolver: TimeResolver, timezone: str = "Asia/Jerusalem"):
        self._llm = llm
        self._times = time_resolver
        self._timezone = timezone
        self._system = load_prompt()

    def extract(self, content: str, insert_time: Optional[datetime], trace: bool = False,
                mode: str = "auto") -> dict:
        """The result for one report. Raises `ModelError` if the model is
        needed and fails."""
        content = content or ""
        if mode == "model":
            return self._with_model(content, insert_time, trace,
                                    [Escalation("forced", "mode=model")])
        found = rules.run(content, insert_time)
        if found.escalations and mode != "rules":
            return self._with_model(content, insert_time, trace, found.escalations)
        return self._with_rules(content, insert_time, trace, found)

    def _with_rules(self, content, insert_time, trace, found: rules.RulesResult) -> dict:
        needs_model = bool(found.escalations)
        decision = _decision_steps(found.escalations, model_called=False)
        if needs_model:
            decision.append("← mode=rules: נדרש מודל, ולכן הדיווח לא ייכתב לטבלה")
        result = self._result(content, insert_time, found.time, found.coordinates,
                              found.coordinate_warnings, None, None, "rules",
                              found.escalations, needs_model)
        if trace:
            result["trace"] = {
                "anchor": self._anchor_line(insert_time), "decision": decision,
                "system_prompt": None, "user_turn": None, "model": None,
                "time_steps": found.time.steps, "coordinate_steps": found.coordinate_steps,
            }
        return result

    def _with_model(self, content, insert_time, trace, reasons: List[Escalation]) -> dict:
        user_turn = self._user_turn(content, insert_time)
        meta: dict = {}
        reply = self._llm.complete_json(self._system, user_turn, SCHEMA, meta=meta)
        time = self._times.resolve(reply, content, insert_time)
        found, warnings, steps = coordinate_selection.select(content, reply.get("coordinates"))
        result = self._result(content, insert_time, time, found, warnings,
                              _text(reply.get("location_text")), _text(reply.get("reasoning")),
                              "model", reasons, False)
        if trace:
            result["trace"] = {
                "anchor": self._anchor_line(insert_time),
                "decision": _decision_steps(reasons, model_called=True),
                "system_prompt": self._system, "user_turn": user_turn,
                "model": {**_model_meta(meta), "reply": reply},
                "time_steps": time.steps, "coordinate_steps": steps,
            }
        return result

    @staticmethod
    def _result(content, insert_time, time: TimeResult, found, coordinate_warnings,
                location_text, reasoning, method, reasons, needs_model) -> dict:
        return {
            "content": content,
            "insert_time": _iso(insert_time),
            "event_time": _iso(time.value),
            "time": time.as_dict(),
            "location": {
                "coordinates": [c.as_dict() for c in found],
                "geo_wkt": coords.to_wkt(found),
                "location_text": location_text,
            },
            "reasoning": reasoning,
            "method": method,
            "escalated_because": [r.as_dict() for r in reasons],
            "needs_model": needs_model,
            "warnings": time.warnings + coordinate_warnings,
        }

    def _anchor_line(self, insert_time: Optional[datetime]) -> str:
        if insert_time is None:
            return "insert_time: לא ידוע"
        return "insert_time: %s (יום %s), %s" % (
            insert_time.isoformat(timespec="minutes"),
            _HEBREW_WEEKDAYS[insert_time.weekday()], self._timezone,
        )

    def _user_turn(self, content: str, insert_time: Optional[datetime]) -> str:
        return '%s\n\nהדיווח:\n"""\n%s\n"""' % (self._anchor_line(insert_time), content.strip())


def _decision_steps(reasons: List[Escalation], model_called: bool) -> List[str]:
    """Why the rules were enough, or why the model was called -- in Hebrew."""
    if not reasons:
        return ["✓ אין ביטוי זמן יחסי, אין כמה שעות, ואין טקסט שנראה כמו נ\"צ ולא פוענח",
                "← החוקים הספיקו, המודל לא נקרא"]
    steps = ['✗ %s: "%s"' % (_REASON_HE.get(r.code, r.code), r.evidence) for r in reasons]
    if model_called:
        steps.append("← לכן המודל נקרא")
    return steps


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

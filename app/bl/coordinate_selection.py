"""Which coordinates a report has: the text's own, plus the model's, checked.

Returns the coordinates kept, the warnings, and one step per coordinate
looked at -- where it came from, whether it was kept and why, and every
grid reading tried (`coordinates.explain`) -- for the UI's trace.
"""

from typing import List, Tuple

from app.bl import coordinates as coords

_GRID_HE = {
    "UTM36N": "UTM 36N מלא",
    "UTM36N_SHORT": "UTM 36N מקוצר (ה-3 המוביל של הצפון הושמט)",
    "ITM": "רשת ישראל החדשה (ITM)",
    "WGS84": "מעלות עשרוניות (WGS84)",
}


def select(content: str, from_model) -> Tuple[List[coords.Coordinate], List[str], List[dict]]:
    warnings: List[str] = []
    steps: List[dict] = []
    found = coords.find_coordinates(content)
    for coordinate in found:
        steps.append(_step("text", coordinate.raw, True, _kept_note(coordinate)))
    seen = {c.key() for c in found}
    for raw in from_model if isinstance(from_model, list) else []:
        _from_model(str(raw), content, found, seen, warnings, steps)
    for coordinate in found:
        warnings.extend("%s: %s" % (coordinate.raw, w) for w in coordinate.warnings)
    return found, warnings, steps


def _from_model(raw, content, found, seen, warnings, steps) -> None:
    parsed = coords.find_coordinates(raw)
    if not parsed:
        warnings.append("model coordinate %r is not a recognised grid; dropped" % raw)
        steps.append(_step("model", raw, False,
                           "המודל החזיר את זה כנ\"צ, אבל הספרות לא מתאימות לאף רשת באזור"))
        return
    for coordinate in parsed:
        if not coords.digits_in(content, coordinate):
            warnings.append("model coordinate %r is not in the report; dropped" % raw)
            steps.append(_step("model", raw, False,
                               "הספרות לא כתובות בדיווח, כך שהמודל המציא אותן. נזרק"))
        elif coordinate.key() in seen:
            # Already explained by the text scan's own step: no readings again.
            steps.append(dict(_step("model", raw, True, "המודל אישר נ\"צ שכבר נמצא בסריקת הטקסט"),
                              readings=[]))
        else:
            seen.add(coordinate.key())
            found.append(coordinate)
            steps.append(_step("model", raw, True, "המודל מצא נ\"צ שהסריקה פספסה, "
                                                   "והספרות שלו כתובות בדיווח. " + _kept_note(coordinate)))


def _kept_note(coordinate: coords.Coordinate) -> str:
    note = "זוהה כ%s ← %.6f, %.6f" % (_GRID_HE[coordinate.grid], coordinate.lat, coordinate.lon)
    if coordinate.warnings:
        note += ". יותר מקריאה אחת נופלת בתוך האזור, ונבחר הסדר שבו נכתב"
    return note


def _step(source: str, raw: str, kept: bool, note: str) -> dict:
    return {"source": source, "raw": raw, "kept": kept, "note": note,
            "readings": coords.explain(raw)}

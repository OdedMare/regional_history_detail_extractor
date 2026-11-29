"""Which coordinates a report has: the text's own, plus the model's, checked.

Returns the coordinates kept, the warnings, and one step per coordinate
looked at -- where it came from, whether it was kept and why, and every
grid reading tried (`coordinates.explain`) -- for the UI's trace.
"""

from typing import List, Tuple

from app.bl import coordinates as coords
from app.bl import model_coordinates

_AREA_HE = {"core": "ישראל, איו\"ש ועזה", "extended": "מדינה שכנה"}


def grid_he(grid: str) -> str:
    """UTM36N -> "UTM אזור 36", UTM36N_SHORT -> "... מקוצר", ITM, WGS84."""
    if grid.startswith("UTM"):
        zone = "".join(ch for ch in grid if ch.isdigit())
        if grid.endswith("_SHORT"):
            return "UTM אזור %s מקוצר (ה-3 המוביל של הצפון הושמט)" % zone
        return "UTM אזור %s" % zone
    return {"ITM": "רשת ישראל החדשה (ITM)", "WGS84": "מעלות (WGS84)"}.get(grid, grid)


def select(content: str, from_model) -> Tuple[List[coords.Coordinate], List[str], List[dict]]:
    warnings: List[str] = []
    steps: List[dict] = []
    found = coords.find_coordinates(content)
    for coordinate in found:
        steps.append(_mark(_step("text", coordinate.raw, True, _kept_note(coordinate)), coordinate))
    seen = {c.key() for c in found}
    for item in from_model if isinstance(from_model, list) else []:
        _from_model(item, content, found, seen, warnings, steps)
    for coordinate in found:
        warnings.extend("%s: %s" % (coordinate.raw, w) for w in coordinate.warnings)
    return found, warnings, steps


def _from_model(item, content, found, seen, warnings, steps) -> None:
    if isinstance(item, dict):
        _structured(item, content, found, seen, warnings, steps)
        return
    raw = str(item)  # a plain string: an older reply shape, or a lenient server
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


def _structured(item: dict, content, found, seen, warnings, steps) -> None:
    """The model's parts of one coordinate, checked by `model_coordinates`."""
    checked = model_coordinates.check(item, content)
    if checked.coordinate is None:
        warnings.append(checked.warning)
        steps.append(_step_with("model", checked.raw, False, checked.note, checked.readings))
        return
    coordinate = checked.coordinate
    if coordinate.key() in seen:
        steps.append(_step_with("model", checked.raw, True,
                                checked.note + ". אותו נ\"צ כבר נמצא בסריקת הטקסט", []))
        return
    seen.add(coordinate.key())
    found.append(coordinate)
    steps.append(_mark(_step_with("model", checked.raw, True,
                                  checked.note + ". הסריקה פספסה אותו. " + _kept_note(coordinate),
                                  checked.readings), coordinate))


def _mark(step: dict, coordinate: coords.Coordinate) -> dict:
    """Flag the reading that became `coordinate`, so nobody has to guess it."""
    for reading in step["readings"]:
        reading["chosen"] = False
    for reading in step["readings"]:
        if reading["grid"] == coordinate.grid and \
                (round(reading["lat"], 5), round(reading["lon"], 5)) == coordinate.key():
            reading["chosen"] = True
            break
    return step


def _step_with(source: str, raw: str, kept: bool, note: str, readings) -> dict:
    return {"source": source, "raw": raw, "kept": kept, "note": note, "readings": readings}


def _kept_note(coordinate: coords.Coordinate) -> str:
    note = "זוהה כ%s ← %.6f, %.6f (%s)" % (
        grid_he(coordinate.grid), coordinate.lat, coordinate.lon,
        _AREA_HE.get(coordinate.area or "", "מחוץ לאזורים"))
    if any(w.startswith("ambiguous") for w in coordinate.warnings):
        note += ". גם קריאה אחרת של אותן ספרות נופלת באזורי הדיווח; נבחרה לפי הסדר: " \
                "ישראל/איו\"ש/עזה קודם, אחר כך הסדר שבו נכתב, אחר כך UTM לפני ITM"
    return note


def _step(source: str, raw: str, kept: bool, note: str) -> dict:
    return {"source": source, "raw": raw, "kept": kept, "note": note,
            "readings": coords.explain(raw)}

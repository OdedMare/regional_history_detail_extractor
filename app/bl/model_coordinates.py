"""A coordinate the model found, checked and converted by code.

The model reads any notation -- a UTM zone prefix (`N36 714103 3594828`,
`36N 714103E 3594828N`), E/N or X/Y labels, any separator, degrees with
minutes and seconds -- and returns its parts (`prompts/extract.md`):

    {"raw": "N36 714103 3594828", "system": "utm", "zone": 36,
     "easting": "714103", "northing": "3594828", "lat": null, "lon": null}

Code never takes its word for the result:

1. `raw` must be in the report (spacing and bidi marks aside), or at least
   every number in it must be.
2. Every number the model used must be in `raw`: it may split a notation,
   never complete, convert or invent digits.
3. Code converts (pyproj; degrees/minutes/seconds by arithmetic here) and
   chooses (`coordinates.choose`). The model's own reading is tried first;
   the other order and the other grids are tried after it.
"""

import re
from typing import List, Optional, Tuple

from app.bl import coordinates as coords

_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_INVISIBLE = re.compile(r"[\s‎‏‪-‮⁦-⁩]+")
# A hemisphere letter counts only standing alone ("32.47N", "N 32.47"), not
# inside a word ("deg", "lon").
_NEGATIVE = re.compile(r"(?<![A-Za-z])[SW](?![A-Za-z])|דרום|מערב", re.IGNORECASE)
_LAT_WORD = re.compile(r"(?<![A-Za-z])[NS](?![A-Za-z])|צפון|דרום|\blat", re.IGNORECASE)
_LON_WORD = re.compile(r"(?<![A-Za-z])[EW](?![A-Za-z])|מזרח|מערב|\blon", re.IGNORECASE)
_ITM_EPSG = 2039

Readings = List[Tuple[str, coords.Coordinate]]


class Checked:
    """The outcome for one model coordinate."""

    def __init__(self, raw: str, coordinate=None, readings=None, note: str = "", warning: str = ""):
        self.raw = raw
        self.coordinate: Optional[coords.Coordinate] = coordinate
        self.readings: List[dict] = readings or []
        self.note = note
        self.warning = warning


def check(item: dict, content: str) -> Checked:
    raw = str(item.get("raw") or "").strip()
    if not raw:
        return Checked(raw, note="המודל החזיר נ\"צ בלי הטקסט שלו. נזרק",
                       warning="model coordinate without raw text; dropped")
    if not _written_in(raw, content):
        return Checked(raw, note="הטקסט והספרות האלה לא כתובים בדיווח, כך שהמודל המציא אותם. נזרק",
                       warning="model coordinate %r is not in the report; dropped" % raw)
    system = str(item.get("system") or "grid").lower()
    if system == "geo":
        return _geo(item, raw)
    return _grid(item, raw, system)


def _grid(item: dict, raw: str, system: str) -> Checked:
    e_text, n_text = _digits(item.get("easting")), _digits(item.get("northing"))
    if not e_text or not n_text:
        return _unreadable(raw, "חסרים easting או northing")
    if not (_in_raw(e_text, raw) and _in_raw(n_text, raw)):
        return _unreadable(raw, "המודל השתמש בספרות שלא כתובות בנ\"צ עצמו")
    readings: Readings = []
    orders = (("as_written", (e_text, n_text)), ("swapped", (n_text, e_text)))
    # What the report states (a written zone, a named grid), in the model's
    # own order, is read first and wins if it lands inside an area. The
    # swapped order is a guess, not a statement: it goes with the rest.
    zone = _zone(item.get("zone"))
    stated_reading = _stated(system, zone, e_text, n_text, raw)
    swapped_reading = _stated(system, zone, n_text, e_text, raw)
    if stated_reading is not None:
        readings.append(("as_written", stated_reading))
    stated = len(readings)
    if swapped_reading is not None:
        readings.append(("swapped", swapped_reading))
    # Whatever the model said, the digits' own readings are tried after it.
    for order, (e, n) in orders:
        readings.extend((order, c) for c in coords.candidates(e, n, raw))
    expected = "ITM" if system == "itm" else ("UTM%d" % zone if system == "utm" and zone else None)
    return _choose(raw, readings, _system_he(system, zone), stated, expected)


def _stated(system: str, zone: Optional[int], e_text: str, n_text: str,
            raw: str) -> Optional[coords.Coordinate]:
    """The reading the named system gives, if its digits fit that system."""
    if system == "utm" and zone is not None:
        return coords.utm(zone, e_text, n_text, raw)
    if system == "itm" and len(e_text) == 6 and len(n_text) == 6 \
            and 100_000 <= int(e_text) <= 350_000:
        return coords.project("ITM", _ITM_EPSG, int(e_text), int(n_text), raw)
    return None


def _geo(item: dict, raw: str) -> Checked:
    lat_text, lon_text = str(item.get("lat") or ""), str(item.get("lon") or "")
    first, second = _angle(lat_text), _angle(lon_text)
    if first is None or second is None:
        return _unreadable(raw, "קו הרוחב או קו האורך אינם מעלות תקינות")
    if not all(_in_raw(n, raw) for n in _NUMBER.findall(lat_text + " " + lon_text)):
        return _unreadable(raw, "המודל השתמש בספרות שלא כתובות בנ\"צ עצמו")
    # A hemisphere letter decides which is which, whatever field it came in.
    swapped = bool(_LON_WORD.search(lat_text) and _LAT_WORD.search(lon_text))
    pairs = [("as_written", (first, second)), ("swapped", (second, first))]
    if swapped:
        pairs.reverse()
    readings = [(order, coords.Coordinate(raw, "WGS84", lat, lon, area=coords.area_of(lat, lon)))
                for order, (lat, lon) in pairs]
    return _choose(raw, readings, "מעלות (WGS84)")


def _angle(text: str) -> Optional[float]:
    """`32.4701`, `32°28.205'`, `32°28'12.3"N`, `N 32 28 12` -> decimal degrees."""
    numbers = _NUMBER.findall(text)
    if not 1 <= len(numbers) <= 3 or (len(numbers) > 1 and "." in numbers[0]):
        return None
    parts = [float(n) for n in numbers] + [0.0, 0.0]
    degrees, minutes, seconds = parts[:3]
    if minutes >= 60 or seconds >= 60:
        return None
    value = degrees + minutes / 60 + seconds / 3600
    return -value if _NEGATIVE.search(text) else value


def _choose(raw: str, readings: Readings, how: str, stated: int = 0,
            expected: Optional[str] = None) -> Checked:
    unique, seen = [], set()
    for index, (order, c) in enumerate(readings):
        if (order, c.grid, c.key()) not in seen:
            seen.add((order, c.grid, c.key()))
            unique.append((order, c))
        elif index < stated:
            stated -= 1
    dicts = [coords.reading(order, c) for order, c in unique]
    chosen = coords.choose(unique, stated=stated)
    if chosen is None:
        return Checked(raw, readings=dicts, note="אף קריאה של הספרות לא נופלת באזורי הדיווח. נזרק",
                       warning="model coordinate %r falls outside every area; dropped" % raw)
    order, coordinate = chosen
    note = "המודל זיהה: %s" % how
    mismatch = not coordinate.grid.startswith(expected) if expected \
        else (order, coordinate.grid) != (unique[0][0], unique[0][1].grid)
    if mismatch:
        note += ". הקריאה של המודל לא התאימה, ולכן נבחרה קריאה אחרת של אותן ספרות"
        coordinate.warnings.append("the model's reading was not the best fit; another reading was used")
    return Checked(raw, coordinate, dicts, note)


def _unreadable(raw: str, why: str) -> Checked:
    return Checked(raw, note="%s. נזרק" % why,
                   warning="model coordinate %r could not be read: %s" % (raw, why))


def _written_in(raw: str, content: str) -> bool:
    if _squash(raw) in _squash(content):
        return True
    numbers = _NUMBER.findall(raw)
    return bool(numbers) and all(n in content for n in numbers)


def _in_raw(number: str, raw: str) -> bool:
    return number in raw or number.lstrip("0") in raw


def _squash(text: str) -> str:
    return _INVISIBLE.sub("", text).lower()


def _digits(value) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _zone(value) -> Optional[int]:
    try:
        zone = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return zone if 1 <= zone <= 60 else None


def _system_he(system: str, zone: Optional[int]) -> str:
    if system == "utm":
        return "UTM אזור %s" % zone if zone else "UTM"
    return {"itm": "רשת ישראל (ITM)"}.get(system, "זוג מספרי רשת")

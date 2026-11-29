"""The regex scan: coordinates written in the usual shapes, found without
the model. The model handles every other notation (`model_coordinates.py`);
this runs on every report regardless, so a coordinate the model misses is
not lost.

Shapes:

- two grid numbers with a separator: `/ \\ , ; : | _ - – —`
  (`714103/594828`, `234500-444444`, `123456;123455`)
- the same separated by spaces only, right after a marker
  (`נ"צ`, `N36`, `36N`, `UTM`, `ITM`, `geo`…): `N36 714103 3594828`
- decimal degrees, either order: `32.4701, 35.2781`
"""

import re
from typing import List, Optional, Tuple

from app.bl.coordinates.areas import area_of
from app.bl.coordinates.choice import choose
from app.bl.coordinates.grids import candidates, utm
from app.bl.coordinates.model import Coordinate, reading

_SEP = r"\s*[/\\,;:|_\-–—]\s*"
_GRID_PAIR = re.compile(r"(?<![\d.:])(\d{6,7})(?:\.\d+)?" + _SEP + r"(\d{6,7})(?:\.\d+)?(?![\d.:])")
_SPACED_PAIR = re.compile(r"(?<![\d.])(\d{6,7})\s+(\d{6,7})(?![\d.])")
_MARKER = re.compile(
    r"(נ\W{0,2}צ|נקודת ציון|נקודת|קואורדינט|coord|grid|utm|itm|geo|[NS]\s?3[5-7]|3[5-7]\s?[NSR]\b)",
    re.IGNORECASE,
)
_MARKER_WINDOW = 30
# A UTM zone written right before the numbers: "N36 ", "36N ", "UTM 37N: ".
_ZONE_BEFORE = re.compile(r"(?:\b[NS]\s?(\d{1,2})|\b(\d{1,2})\s?[NSR])\s*[:\-]?\s*$", re.IGNORECASE)
_DECIMAL_PAIR = re.compile(
    r"(?<![\d.])[NnEe]?\s*(\d{2}\.\d{3,})\s*°?\s*[NnEe]?"
    r"\s*[,/;\s]\s*[NnEe]?\s*(\d{2}\.\d{3,})\s*°?\s*[NnEe]?(?![\d.])"
)


def find_coordinates(text: str) -> List[Coordinate]:
    """Every coordinate written in `text`, in order, without duplicates."""
    found: List[Tuple[int, Coordinate]] = []
    taken: List[Tuple[int, int]] = []
    for match in _GRID_PAIR.finditer(text):
        zone = _zone_before(text, match.start())
        _add(found, taken, match, _grid(match.group(1), match.group(2), match.group(0), zone))
    for match in _SPACED_PAIR.finditer(text):
        before = text[max(0, match.start() - _MARKER_WINDOW):match.start()]
        if _MARKER.search(before) and not _overlaps(taken, match.span()):
            zone = _zone_before(text, match.start())
            _add(found, taken, match, _grid(match.group(1), match.group(2), match.group(0), zone))
    for match in _DECIMAL_PAIR.finditer(text):
        if not _overlaps(taken, match.span()):
            _add(found, taken, match, _decimal(match.group(1), match.group(2), match.group(0)))
    found.sort(key=lambda item: item[0])
    return dedupe([coordinate for _, coordinate in found])


def explain(raw: str) -> List[dict]:
    """Every reading tried for one written coordinate, in an area or not."""
    match = _GRID_PAIR.search(raw) or _SPACED_PAIR.search(raw)
    if match:
        zone = _zone_before(raw, match.start())
        return [reading(order, c) for order, c in _grid_readings(match.group(1), match.group(2), raw, zone)]
    match = _DECIMAL_PAIR.search(raw)
    if match:
        return [reading(order, c) for order, c in _decimal_readings(match.group(1), match.group(2), raw)]
    return []


def dedupe(coordinates: List[Coordinate]) -> List[Coordinate]:
    seen, unique = set(), []
    for coordinate in coordinates:
        if coordinate.key() not in seen:
            seen.add(coordinate.key())
            unique.append(coordinate)
    return unique


def digits_in(text: str, coordinate: Coordinate) -> bool:
    """Whether every number of `coordinate.raw` is written in `text`."""
    numbers = re.findall(r"\d+(?:\.\d+)?", coordinate.raw)
    return len(numbers) >= 2 and all(number in text for number in numbers)


def to_wkt(coordinates: List[Coordinate]) -> Optional[str]:
    """POINT for one coordinate, MULTIPOINT for several, None for none."""
    if not coordinates:
        return None
    points = ["%.7f %.7f" % (c.lon, c.lat) for c in coordinates]
    if len(points) == 1:
        return "POINT(%s)" % points[0]
    return "MULTIPOINT(%s)" % ", ".join("(%s)" % p for p in points)


def _grid_readings(first: str, second: str, raw: str,
                   zone: Optional[int] = None) -> List[Tuple[str, Coordinate]]:
    """A written zone's readings first, then what the digits fit."""
    readings: List[Tuple[str, Coordinate]] = []
    if zone is not None:
        for order, (e, n) in (("as_written", (first, second)), ("swapped", (second, first))):
            reading_ = utm(zone, e, n, raw)
            if reading_ is not None:
                readings.append((order, reading_))
    readings += [("as_written", c) for c in candidates(first, second, raw)]
    readings += [("swapped", c) for c in candidates(second, first, raw)]
    return readings


def _grid(first: str, second: str, raw: str, zone: Optional[int] = None) -> Optional[Coordinate]:
    readings = _grid_readings(first, second, raw, zone)
    stated = sum(1 for c in readings if zone is not None and c[1].grid.startswith("UTM%d" % zone)) \
        if zone is not None else 0
    chosen = choose(readings, stated=min(stated, 2))
    return chosen[1] if chosen else None


def _zone_before(text: str, start: int) -> Optional[int]:
    match = _ZONE_BEFORE.search(text[max(0, start - 12):start])
    if not match:
        return None
    zone = int(match.group(1) or match.group(2))
    return zone if 1 <= zone <= 60 else None


def _decimal_readings(first: str, second: str, raw: str) -> List[Tuple[str, Coordinate]]:
    a, b = float(first), float(second)
    return [(order, Coordinate(raw.strip(), "WGS84", lat, lon, area=area_of(lat, lon)))
            for order, (lat, lon) in (("as_written", (a, b)), ("swapped", (b, a)))]


def _decimal(first: str, second: str, raw: str) -> Optional[Coordinate]:
    chosen = choose(_decimal_readings(first, second, raw))
    return chosen[1] if chosen else None


def _add(found, taken, match, coordinate):
    if coordinate is not None:
        found.append((match.start(), coordinate))
        taken.append(match.span())


def _overlaps(taken, span) -> bool:
    return any(start < span[1] and span[0] < end for start, end in taken)

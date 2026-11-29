"""Coordinates in a report's text, read and converted to WGS84 -- no model.

The reports write grid references in several shapes, and the digits alone
say which grid they are, because the easting ranges do not overlap:

| Written | Grid | Example |
|---|---|---|
| 6 / 7 digits | UTM 36N (EPSG:32636), full | `702818/3500548` (Hebron) |
| 6 / 6 digits, easting 550k-850k | UTM 36N with the leading `3` of the northing dropped | `714103/594828` (Jenin) |
| 6 / 6 digits, easting 100k-300k | Israeli TM Grid (EPSG:2039) | `219000/626000` |
| `dd.ddd, dd.ddd` | WGS84 decimal degrees, either order | `32.47, 35.28` |

Both orders (easting first or northing first) are tried; a reading counts
only if it lands inside the region (`_REGION`). The written order wins when
both do, and the result says so in `warnings`.

The model is asked for the coordinates too (`extractor.py`), but whatever it
returns is parsed here, and kept only if its digits are in the report:
a coordinate that is not in the text is not a coordinate of the report.
"""

import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import List, Optional, Tuple

from pyproj import Transformer

# lat_min, lat_max, lon_min, lon_max: Israel, Judea and Samaria, Gaza.
_REGION = (29.4, 33.4, 34.2, 35.95)

_SEP = r"\s*[/\\,;|\-]\s*"
_GRID_PAIR = re.compile(r"(?<![\d.])(\d{6,7})(?:\.\d+)?" + _SEP + r"(\d{6,7})(?:\.\d+)?(?![\d.])")
# Separated by whitespace alone only right after a coordinate marker, so a
# run of unrelated numbers is not read as a grid reference.
_SPACED_PAIR = re.compile(r"(?<![\d.])(\d{6,7})\s+(\d{6,7})(?![\d.])")
_MARKER = re.compile(r"(נ\W{0,2}צ|נקודת ציון|נקודת|קואורדינט|coord|grid)", re.IGNORECASE)
_MARKER_WINDOW = 30
_DECIMAL_PAIR = re.compile(
    r"(?<![\d.])[NnEe]?\s*(\d{2}\.\d{3,})\s*°?\s*[NnEe]?"
    r"\s*[,/;\s]\s*[NnEe]?\s*(\d{2}\.\d{3,})\s*°?\s*[NnEe]?(?![\d.])"
)


@dataclass
class Coordinate:
    raw: str
    grid: str
    lat: float
    lon: float
    easting: Optional[float] = None
    northing: Optional[float] = None
    warnings: List[str] = field(default_factory=list)

    def key(self) -> Tuple[float, float]:
        return round(self.lat, 5), round(self.lon, 5)

    def as_dict(self) -> dict:
        data = asdict(self)
        data["lat"], data["lon"] = round(self.lat, 6), round(self.lon, 6)
        return data


@lru_cache(maxsize=None)
def _to_wgs84(epsg: int) -> Transformer:
    return Transformer.from_crs(epsg, 4326, always_xy=True)


def find_coordinates(text: str) -> List[Coordinate]:
    """Every coordinate written in `text`, in order, without duplicates."""
    found: List[Tuple[int, Coordinate]] = []
    taken: List[Tuple[int, int]] = []
    for match in _GRID_PAIR.finditer(text):
        _add(found, taken, match, _grid(match.group(1), match.group(2), match.group(0)))
    for match in _SPACED_PAIR.finditer(text):
        before = text[max(0, match.start() - _MARKER_WINDOW):match.start()]
        if _MARKER.search(before) and not _overlaps(taken, match.span()):
            _add(found, taken, match, _grid(match.group(1), match.group(2), match.group(0)))
    for match in _DECIMAL_PAIR.finditer(text):
        if not _overlaps(taken, match.span()):
            _add(found, taken, match, _decimal(match.group(1), match.group(2), match.group(0)))
    found.sort(key=lambda item: item[0])
    return dedupe([coordinate for _, coordinate in found])


def dedupe(coordinates: List[Coordinate]) -> List[Coordinate]:
    seen, unique = set(), []
    for coordinate in coordinates:
        if coordinate.key() not in seen:
            seen.add(coordinate.key())
            unique.append(coordinate)
    return unique


def digits_in(text: str, coordinate: Coordinate) -> bool:
    """Whether both numbers of `coordinate.raw` are written in `text`."""
    numbers = re.findall(r"\d+(?:\.\d+)?", coordinate.raw)
    return len(numbers) >= 2 and all(number in text for number in numbers[:2])


def to_wkt(coordinates: List[Coordinate]) -> Optional[str]:
    """POINT for one coordinate, MULTIPOINT for several, None for none."""
    if not coordinates:
        return None
    points = ["%.7f %.7f" % (c.lon, c.lat) for c in coordinates]
    if len(points) == 1:
        return "POINT(%s)" % points[0]
    return "MULTIPOINT(%s)" % ", ".join("(%s)" % p for p in points)


def _add(found, taken, match, coordinate):
    if coordinate is not None:
        found.append((match.start(), coordinate))
        taken.append(match.span())


def _overlaps(taken, span) -> bool:
    return any(start < span[1] and span[0] < end for start, end in taken)


def _grid(first: str, second: str, raw: str) -> Optional[Coordinate]:
    readings = _grid_readings(first, second, raw) + _grid_readings(second, first, raw)
    if not readings:
        return None
    chosen = readings[0]
    others = {(r.grid, r.key()) for r in readings[1:]} - {(chosen.grid, chosen.key())}
    if others:
        chosen.warnings.append("ambiguous: %d other readings fall inside the region" % len(others))
    return chosen


def explain(raw: str) -> List[dict]:
    """Every reading tried for one written coordinate, in region or not --
    the trace behind the choice `find_coordinates` made."""
    match = _GRID_PAIR.search(raw) or _SPACED_PAIR.search(raw)
    readings = []
    if match:
        a, b = match.group(1), match.group(2)
        for order, (e_text, n_text) in (("as_written", (a, b)), ("swapped", (b, a))):
            for coordinate, in_region in _grid_candidates(e_text, n_text, raw):
                readings.append(_reading(order, coordinate, in_region))
        return readings
    match = _DECIMAL_PAIR.search(raw)
    if match:
        a, b = float(match.group(1)), float(match.group(2))
        for order, (lat, lon) in (("as_written", (a, b)), ("swapped", (b, a))):
            readings.append(_reading(order, Coordinate(raw, "WGS84", lat, lon), _in_region(lat, lon)))
    return readings


def _reading(order: str, coordinate: Coordinate, in_region: bool) -> dict:
    return {"order": order, "grid": coordinate.grid, "lat": round(coordinate.lat, 6),
            "lon": round(coordinate.lon, 6), "easting": coordinate.easting,
            "northing": coordinate.northing, "in_region": in_region}


def _grid_readings(e_text: str, n_text: str, raw: str) -> List[Coordinate]:
    return [c for c, in_region in _grid_candidates(e_text, n_text, raw) if in_region]


def _grid_candidates(e_text: str, n_text: str, raw: str) -> List[Tuple[Coordinate, bool]]:
    """Every grid these digits fit by their ranges, each with whether it
    lands inside the region."""
    easting, northing = int(e_text), int(n_text)
    candidates = []
    if len(e_text) == 6 and 550_000 <= easting <= 850_000:
        if len(n_text) == 7 and 3_200_000 <= northing <= 3_800_000:
            candidates.append(("UTM36N", 32636, northing))
        elif len(n_text) == 6 and 200_000 <= northing <= 800_000:
            candidates.append(("UTM36N_SHORT", 32636, northing + 3_000_000))
    if len(e_text) == 6 and len(n_text) == 6 and 100_000 <= easting <= 300_000 \
            and 350_000 <= northing <= 850_000:
        candidates.append(("ITM", 2039, northing))
    readings = []
    for grid, epsg, full_northing in candidates:
        lon, lat = _to_wgs84(epsg).transform(easting, full_northing)
        readings.append((Coordinate(raw.strip(), grid, lat, lon, easting, full_northing),
                         _in_region(lat, lon)))
    return readings


def _decimal(first: str, second: str, raw: str) -> Optional[Coordinate]:
    a, b = float(first), float(second)
    for lat, lon in ((a, b), (b, a)):
        if _in_region(lat, lon):
            return Coordinate(raw.strip(), "WGS84", lat, lon)
    return None


def _in_region(lat: float, lon: float) -> bool:
    lat_min, lat_max, lon_min, lon_max = _REGION
    return lat_min <= lat <= lat_max and lon_min <= lon <= lon_max

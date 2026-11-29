"""Grid numbers to WGS84 (pyproj).

Two unlabelled numbers are tried as every grid their digit counts allow:

| Digits | Read as |
|---|---|
| 6 / 7 | Full UTM, zone 36; zones 37 and 35 only if 36 lands outside every area |
| 6 / 6 | Shortened UTM zone 36 (the northing's leading `3` dropped: the reports' usual form) |
| 6 / 6 | ITM (EPSG:2039) |

With the wider area (Egypt to Syria) the ranges overlap, so the digits no
longer decide alone: `choice.py` does, and says when it had to.
"""

from functools import lru_cache
from typing import List, Optional

from pyproj import Transformer

from app.bl.coordinates.areas import area_of
from app.bl.coordinates.model import Coordinate

_ITM_EPSG = 2039
_UTM_NORTH_EPSG = 32600
_DEFAULT_ZONE = 36
_FALLBACK_ZONES = (37, 35)
_SHORT_OFFSET = 3_000_000


@lru_cache(maxsize=None)
def _to_wgs84(epsg: int) -> Transformer:
    return Transformer.from_crs(epsg, 4326, always_xy=True)


def project(grid: str, epsg: int, easting: int, northing: int, raw: str) -> Coordinate:
    lon, lat = _to_wgs84(epsg).transform(easting, northing)
    return Coordinate(raw.strip(), grid, lat, lon, easting, northing, area_of(lat, lon))


def utm(zone: int, e_text: str, n_text: str, raw: str) -> Optional[Coordinate]:
    """A UTM reading in a known zone; a 6-digit northing is the shortened form."""
    e_text = _easting(e_text)
    if len(e_text) != 6 or len(n_text) not in (6, 7) or not 1 <= zone <= 60:
        return None
    short = len(n_text) == 6
    northing = int(n_text) + (_SHORT_OFFSET if short else 0)
    grid = "UTM%dN%s" % (zone, "_SHORT" if short else "")
    return project(grid, _UTM_NORTH_EPSG + zone, int(e_text), northing, raw)


def candidates(e_text: str, n_text: str, raw: str) -> List[Coordinate]:
    """Every grid these two numbers fit, in preference order (UTM, then ITM)."""
    e_text = _easting(e_text)
    if len(e_text) != 6 or len(n_text) not in (6, 7):
        return []
    easting, northing = int(e_text), int(n_text)
    readings: List[Coordinate] = []
    if len(n_text) == 7 and 2_400_000 <= northing <= 4_200_000 and easting >= 160_000:
        first = utm(_DEFAULT_ZONE, e_text, n_text, raw)
        readings.append(first)
        if first.area is None:
            readings.extend(utm(z, e_text, n_text, raw) for z in _FALLBACK_ZONES)
    if len(n_text) == 6:
        if easting >= 160_000:
            readings.append(utm(_DEFAULT_ZONE, e_text, n_text, raw))
        if 100_000 <= easting <= 350_000 and 150_000 <= northing <= 950_000:
            readings.append(project("ITM", _ITM_EPSG, easting, northing, raw))
    return readings


def _easting(e_text: str) -> str:
    """A 7-digit easting with a leading zero ("0714103") is a 6-digit one."""
    return e_text[1:] if len(e_text) == 7 and e_text.startswith("0") else e_text

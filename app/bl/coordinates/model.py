"""A coordinate as the result carries it, and a reading as the trace shows it.

Every coordinate carries UTM (`utm_zone`, `utm_easting`, `utm_northing`)
whatever it was written in: a UTM reading keeps its own zone and numbers;
ITM and WGS84 are projected into the zone their longitude falls in (36 for
Israel).
"""

import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import List, Optional, Tuple

from pyproj import Transformer

_UTM_NORTH_EPSG = 32600
_UTM_GRID = re.compile(r"UTM(\d{1,2})N")


@dataclass
class Coordinate:
    raw: str
    grid: str  # UTM36N, UTM36N_SHORT, UTM35N, UTM37N..., ITM, WGS84
    lat: float
    lon: float
    easting: Optional[int] = None
    northing: Optional[int] = None
    area: Optional[str] = None  # "core" / "extended" / None (outside)
    warnings: List[str] = field(default_factory=list)
    utm_zone: Optional[int] = None
    utm_easting: Optional[int] = None
    utm_northing: Optional[int] = None

    def __post_init__(self) -> None:
        if self.utm_zone is None:
            self.utm_zone, self.utm_easting, self.utm_northing = to_utm(
                self.grid, self.lat, self.lon, self.easting, self.northing)

    def key(self) -> Tuple[float, float]:
        return round(self.lat, 5), round(self.lon, 5)

    def as_dict(self) -> dict:
        data = asdict(self)
        data["lat"], data["lon"] = round(self.lat, 6), round(self.lon, 6)
        return data


def reading(order: str, coordinate: Coordinate) -> dict:
    """One reading tried, for the trace."""
    return {"order": order, "grid": coordinate.grid, "lat": round(coordinate.lat, 6),
            "lon": round(coordinate.lon, 6), "easting": coordinate.easting,
            "northing": coordinate.northing, "area": coordinate.area,
            "in_region": coordinate.area is not None}


def to_utm(grid: str, lat: float, lon: float, easting: Optional[int],
           northing: Optional[int]) -> Tuple[int, int, int]:
    """(zone, easting, northing) in UTM north; a UTM reading is kept as written."""
    match = _UTM_GRID.match(grid)
    if match and easting is not None and northing is not None:
        return int(match.group(1)), easting, northing
    zone = min(60, max(1, int((lon + 180) // 6) + 1))
    e, n = _from_wgs84(_UTM_NORTH_EPSG + zone).transform(lon, lat)
    return zone, round(e), round(n)


@lru_cache(maxsize=None)
def _from_wgs84(epsg: int) -> Transformer:
    return Transformer.from_crs(4326, epsg, always_xy=True)

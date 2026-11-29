"""Which of several readings of the same written coordinate wins.

A reading the report states -- its UTM zone is written, or the model named
the system -- wins whenever it lands inside an area: the report said so.
Otherwise, in order: a reading in the core (Israel, Judea and Samaria, Gaza) over one
in a neighbouring country; then the order tried (the written order before
the swapped one); then the grid order (`grids.candidates`: UTM before ITM).
When another reading also lands inside an area, more than a kilometre
away, the chosen one carries a warning naming it.
"""

import math
from typing import List, Optional, Tuple

from app.bl.coordinates.model import Coordinate

_SAME_PLACE_KM = 1.0


def choose(readings: List[Tuple[str, Coordinate]],
           stated: int = 0) -> Optional[Tuple[str, Coordinate]]:
    """`(order, coordinate)` of the winner, or None if none is in an area.
    The first `stated` readings are the ones the report itself states."""
    preferred = [(order, c) for order, c in readings[:stated] if c.area is not None]
    if preferred:
        return _pick(preferred, readings)
    return _pick([(order, c) for order, c in readings if c.area is not None], readings)


def _pick(inside, readings) -> Optional[Tuple[str, Coordinate]]:
    inside_all = [(order, c) for order, c in readings if c.area is not None]
    if not inside:
        return None
    core = [(order, c) for order, c in inside if c.area == "core"]
    order, chosen = (core or inside)[0]
    others = [c for _, c in inside_all if c is not chosen and _km(c, chosen) > _SAME_PLACE_KM]
    if others:
        other = others[0]
        chosen.warnings.append(
            "ambiguous: also readable as %s at %.4f, %.4f (%s); %s was chosen"
            % (other.grid, other.lat, other.lon, _tier(other.area), chosen.grid))
    return order, chosen


def _tier(area: Optional[str]) -> str:
    return "core area" if area == "core" else "neighbouring country"


def _km(a: Coordinate, b: Coordinate) -> float:
    mean_lat = math.radians((a.lat + b.lat) / 2)
    dx = math.radians(a.lon - b.lon) * math.cos(mean_lat)
    dy = math.radians(a.lat - b.lat)
    return 6371.0 * math.hypot(dx, dy)

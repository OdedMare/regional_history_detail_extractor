"""A coordinate as the result carries it, and a reading as the trace shows it."""

from dataclasses import asdict, dataclass, field
from typing import List, Optional, Tuple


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

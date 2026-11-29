"""Where reports come from.

One box per country, not one box around all of them: a single box would
take in the whole eastern Mediterranean, and a pair read in the wrong order
would "land" at sea and look valid. Boxes still over-cover (a box is not a
border), so a reading is a candidate, not a verified place.

`core` is where nearly every report is (Israel, Judea and Samaria, Gaza,
the Golan). A reading there wins over one in a neighbouring country.
"""

from typing import Optional, Tuple

# name, tier, (lat_min, lat_max, lon_min, lon_max)
AREAS: Tuple[Tuple[str, str, Tuple[float, float, float, float]], ...] = (
    ("ישראל, איו\"ש ועזה", "core", (29.40, 33.40, 34.20, 35.95)),
    ("לבנון", "extended", (33.05, 34.70, 35.10, 36.65)),
    ("סוריה", "extended", (32.30, 37.35, 35.70, 42.40)),
    ("ירדן", "extended", (29.15, 33.40, 34.95, 39.35)),
    ("מצרים", "extended", (21.95, 31.70, 24.65, 36.95)),
)


def area_of(lat: float, lon: float) -> Optional[str]:
    """"core", "extended", or None outside every box."""
    tiers = {tier for _, tier, box in AREAS if _inside(lat, lon, box)}
    if "core" in tiers:
        return "core"
    return "extended" if tiers else None


def _inside(lat: float, lon: float, box) -> bool:
    lat_min, lat_max, lon_min, lon_max = box
    return lat_min <= lat <= lat_max and lon_min <= lon <= lon_max

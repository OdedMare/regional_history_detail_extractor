"""Coordinates in a report's text, read and converted to WGS84 -- no model.

| Module | Owns |
|---|---|
| `areas.py` | Where reports come from: the core (Israel, Judea and Samaria, Gaza) and the neighbours (Lebanon, Syria, Jordan, Egypt); `area_of(lat, lon)` |
| `model.py` | `Coordinate` (with its UTM: `to_utm`), and a reading as the trace shows it |
| `grids.py` | Grid numbers to WGS84: UTM by zone, shortened UTM, ITM; the candidates two unlabelled numbers fit |
| `choice.py` | Which reading wins: core before neighbours, then the written order, then UTM before ITM |
| `scan.py` | The regex scan of the text, `explain`, WKT, dedupe |

The model finds coordinates in any notation (`model_coordinates.py`); this
package is the arithmetic and the safety net that runs whether or not the
model found anything.
"""

from app.bl.coordinates.areas import AREAS, area_of
from app.bl.coordinates.choice import choose
from app.bl.coordinates.grids import candidates, project, utm
from app.bl.coordinates.model import Coordinate, reading
from app.bl.coordinates.scan import dedupe, digits_in, explain, find_coordinates, to_wkt

__all__ = [
    "AREAS", "Coordinate", "area_of", "candidates", "choose", "dedupe", "digits_in",
    "explain", "find_coordinates", "project", "reading", "to_wkt", "utm",
]

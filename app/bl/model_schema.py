"""The JSON shape the model is asked for. It changes together with
`prompts/extract.md`, `app/contracts.py`, `docs/API.md` and a test."""

from importlib import resources

from app.bl.time_resolver import PRECISIONS

_COORDINATE = {
    "type": "object",
    "properties": {
        "raw": {"type": "string"},
        "system": {"type": "string", "enum": ["grid", "utm", "itm", "geo"]},
        "zone": {"type": ["integer", "null"]},
        "easting": {"type": ["string", "null"]},
        "northing": {"type": ["string", "null"]},
        "lat": {"type": ["string", "null"]},
        "lon": {"type": ["string", "null"]},
    },
    "required": ["raw", "system", "zone", "easting", "northing", "lat", "lon"],
    "additionalProperties": False,
}

SCHEMA = {
    "type": "object",
    "properties": {
        # First, so the model reasons before it commits to the answer.
        "reasoning": {"type": "string"},
        "event_time": {"type": ["string", "null"]},
        "time_expression": {"type": ["string", "null"]},
        "precision": {"type": "string", "enum": list(PRECISIONS)},
        "coordinates": {"type": "array", "items": _COORDINATE},
        "location_text": {"type": ["string", "null"]},
    },
    "required": ["reasoning", "event_time", "time_expression", "precision",
                 "coordinates", "location_text"],
    "additionalProperties": False,
}



def load_prompt(name: str = "extract") -> str:
    return resources.files("app.bl.prompts").joinpath(name + ".md").read_text("utf-8")

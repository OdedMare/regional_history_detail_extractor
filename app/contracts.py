"""HTTP contracts: request bodies and response shapes.

They are what `/docs` and `/openapi.json` publish, so every field carries a
description. The extractor itself returns plain dicts; FastAPI validates
them against these on the way out.
"""

from datetime import datetime
from typing import List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

# UTM<zone>N (UTM36N, UTM37N, UTM35N…), UTM<zone>N_SHORT (the northing's
# leading 3 dropped), ITM, WGS84.
Grid = str
Area = Literal["core", "extended"]
_GRID_DOC = ("UTM<zone>N (full UTM, e.g. UTM36N, UTM37N), UTM<zone>N_SHORT (6-digit "
             "northing, leading 3 dropped), ITM (EPSG:2039) or WGS84 (degrees).")
_AREA_DOC = ("core: Israel, Judea and Samaria, Gaza. extended: Lebanon, Syria, Jordan, "
             "Egypt (country boxes, not borders).")
TimeSource = Literal["text", "text_clock", "insert_time", "none"]
Precision = Literal["minute", "hour", "part_of_day", "day", "unknown"]
Mode = Literal["auto", "rules", "model"]
_MODE_DOC = ("auto: rules first, the model only when they cannot settle the report. "
             "rules: never the model; a report that needs it is not written. "
             "model: the model always.")
EscalationCode = Literal["relative_time", "several_clocks", "coordinate_hint",
                         "ambiguous_coordinate", "forced"]

_REPORT = "*שומרון-* ז.א בשעה 20:30 סמוך ליצהר, נ.צ 714103/594828, א.נ.א.נ."


# --- Requests ---------------------------------------------------------------

class ExtractRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [
        {"content": _REPORT, "insert_time": "2025-01-23T21:00"},
    ]})

    content: str = Field(min_length=1, description="The report text, as written.")
    insert_time: Optional[datetime] = Field(
        default=None,
        description="When the report was written: the anchor every relative time "
                    "(\"אמש\", \"לפני כשעה\") is resolved against. Naive local time "
                    "in RHX_TIMEZONE; an offset is converted. Defaults to now.",
    )
    trace: bool = Field(False, description="Also return `trace`: the prompt, the model "
                                           "call and every decision step (for the UI).")
    mode: Mode = Field("auto", description=_MODE_DOC)


class ReportRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"dry_run": True}]})

    dry_run: bool = Field(False, description="Extract and return, write nothing.")
    overwrite: bool = Field(
        False, description="Replace an existing event_time / geo. Without it only "
                           "empty columns are filled. No coordinates never clears geo.",
    )
    mode: Mode = Field("auto", description=_MODE_DOC)


class BatchRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [
        {"limit": 20, "dry_run": True},
        {"limit": 200, "since": "2025-01-23T00:00", "until": "2025-01-24T00:00"},
    ]})

    limit: int = Field(50, ge=1, le=1000, description="Most rows to process.")
    since: Optional[datetime] = Field(None, description="Only rows with insert_time >= since.")
    until: Optional[datetime] = Field(None, description="Only rows with insert_time < until.")
    reprocess: bool = Field(False, description="Include rows already processed (extracted_at set).")
    dry_run: bool = Field(False, description="Extract and return, write nothing.")
    overwrite: bool = Field(False, description="As in ReportRequest.")
    mode: Mode = Field("auto", description=_MODE_DOC)


# --- Responses --------------------------------------------------------------

class CoordinateOut(BaseModel):
    raw: str = Field(description="The coordinate exactly as written in the report.")
    grid: Grid = Field(description=_GRID_DOC)
    lat: float = Field(description="WGS84 latitude, 6 decimals.")
    lon: float = Field(description="WGS84 longitude, 6 decimals.")
    easting: Optional[int] = Field(None, description="Grid easting (null for WGS84).")
    northing: Optional[int] = Field(
        None, description="Grid northing, completed (3594828 for a written 594828).")
    area: Area = Field(description=_AREA_DOC)
    warnings: List[str] = Field(default_factory=list,
                                description="e.g. another reading also fell in an area.")


class LocationOut(BaseModel):
    coordinates: List[CoordinateOut] = Field(description="In the order written, deduplicated.")
    geo_wkt: Optional[str] = Field(
        description="POINT for one coordinate, MULTIPOINT for several, null for none. "
                    "SRID 4326, lon lat order. What is written to geo.")
    location_text: Optional[str] = Field(
        description="The place in the report's own words, e.g. \"סמוך ליצהר\".")


class TimeOut(BaseModel):
    value: Optional[str] = Field(description="Local ISO time, minute precision.")
    source: TimeSource = Field(
        description="text: the model's reading, checked. text_clock: an explicit "
                    "\"בשעה HH:MM\" (by the rules, or when the model gave nothing usable), "
                    "on a stated date when the report gives one (R19). insert_time: no time "
                    "in the report. none: no time and no insert_time.")
    expression: Optional[str] = Field(description="The words in the report that were read.")
    precision: Precision = Field(description="How exact the value is.")
    warnings: List[str] = Field(default_factory=list)


class EscalationOut(BaseModel):
    code: EscalationCode = Field(
        description="relative_time: a time the rules do not resolve. several_clocks: more "
                    "than one distinct clock. coordinate_hint: coordinate-like text the scan "
                    "did not read. ambiguous_coordinate: a coordinate with another reading "
                    "in an area. forced: mode=model.")
    evidence: str = Field(description="The words that caused it.")


class ExtractionOut(BaseModel):
    content: str
    insert_time: Optional[str] = Field(description="The anchor used, local ISO.")
    event_time: Optional[str] = Field(description="Same as time.value; written to event_time.")
    time: TimeOut
    location: LocationOut
    reasoning: Optional[str] = Field(
        None, description="The model's own short explanation, in Hebrew, of how it "
                          "read the time and the place. Null on the rules path.")
    method: Literal["rules", "model"] = Field(
        description="rules: settled without the model (location_text is then null). "
                    "model: the model was called.")
    escalated_because: List[EscalationOut] = Field(
        description="Why the model was (or, with mode=rules, would have been) called. "
                    "Empty when the rules were enough.")
    needs_model: bool = Field(
        description="mode=rules only: the report needs the model, so it is not written.")
    warnings: List[str] = Field(description="Everything rejected or doubtful, in English.")


class ReadingOut(BaseModel):
    order: Literal["as_written", "swapped"] = Field(description="Which number was read as easting.")
    grid: Grid = Field(description=_GRID_DOC)
    lat: float
    lon: float
    easting: Optional[int] = None
    northing: Optional[int] = None
    area: Optional[Area] = Field(None, description=_AREA_DOC + " Null: outside every area.")
    in_region: bool = Field(description="area is not null. Only these can be chosen.")
    chosen: bool = Field(False, description="This reading became the coordinate.")


class CoordinateStepOut(BaseModel):
    source: Literal["text", "model"] = Field(description="Found by scanning the text, or "
                                                         "returned by the model.")
    raw: str
    kept: bool
    note: str = Field(description="Why it was kept or dropped, in Hebrew.")
    readings: List[ReadingOut] = Field(description="Every grid reading tried, in region or not.")


class ModelCallOut(BaseModel):
    model: str
    rung: str = Field(description="The output mode the server accepted: json_schema, "
                                  "json_object, plain or merged.")
    attempts: int = Field(description="2 when the first reply was not valid JSON.")
    seconds: float
    prompt_tokens: int
    completion_tokens: int
    reasoning_content: Optional[str] = Field(
        None, description="The model's internal thinking, when the server returns it "
                          "(reasoning models on vLLM/Ollama).")
    reply: dict = Field(description="The model's JSON reply, before any check.")


class TraceOut(BaseModel):
    anchor: str = Field(description="The insert_time line (given to the model, if called).")
    decision: List[str] = Field(description="Rules or model, and why, in Hebrew.")
    system_prompt: Optional[str] = Field(None, description="Null when the model was not called.")
    user_turn: Optional[str] = None
    model: Optional[ModelCallOut] = Field(None, description="Null when the model was not called.")
    time_steps: List[str] = Field(description="How the time was decided, in Hebrew, in order.")
    coordinate_steps: List[CoordinateStepOut]


class ExtractTextOut(ExtractionOut):
    trace: Optional[TraceOut] = Field(None, description="Only when the request asked for it.")


class ReportOut(ExtractionOut):
    id: int
    reporter: Optional[str] = None
    origin_group: Optional[str] = None
    saved: bool = Field(description="Whether the row was written (false on dry_run, "
                                    "and when needs_model).")


class ReportErrorOut(BaseModel):
    id: int
    error: str = Field(description="Hebrew. The row was not written; the next batch retries it.")


class BatchOut(BaseModel):
    selected: int = Field(description="Rows picked for this batch.")
    succeeded: int
    failed: int
    deferred: int = Field(description="mode=rules: rows that need the model; not written, "
                                      "still pending.")
    by_rules: int = Field(description="Rows settled without the model.")
    by_model: int = Field(description="Rows the model was called for.")
    dry_run: bool
    results: List[Union[ReportOut, ReportErrorOut]]


class HealthOut(BaseModel):
    database: bool = Field(description="A SELECT 1 succeeded.")
    model: str = Field(description="RHX_LLM_MODEL.")
    model_url: str = Field(description="RHX_LLM_BASE_URL (normalised).")


class ErrorOut(BaseModel):
    detail: str = Field(description="Hebrew error message.")

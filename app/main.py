"""FastAPI routes and the composition root.

    uvicorn app.main:app --host 0.0.0.0 --port 8000

| Route | Does |
|---|---|
| `GET /health` | database reachable, model configured |
| `POST /extract` | free text in, JSON out; touches no table |
| `POST /reports/{id}/extract` | one row: extract, write back (unless `dry_run`) |
| `POST /batch` | the next unprocessed rows (or a time range): extract, write back |

Interactive docs at `/docs` (Swagger) and `/redoc`; schema at `/openapi.json`.
Contracts in `contracts.py`; the reference in `docs/API.md`.
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.bl.extractor import DetailExtractor
from app.bl.report_service import ReportService
from app.bl.time_resolver import TimeResolver
from app.config import Settings, get_settings
from app.contracts import (
    BatchOut, BatchRequest, ErrorOut, ExtractRequest, ExtractTextOut, HealthOut,
    ReportOut, ReportRequest,
)
from app.dal.database import Database
from app.dal.llm import OpenAIJsonClient
from app.dal.reports_repository import ReportsRepository
from app.errors import ExtractorError

_log = logging.getLogger("rhx")

_DESCRIPTION = """
Extracts **when** and **where** -- by rules first, by the model only when
the rules cannot settle a report -- from Hebrew operational reports in
`regional_history.temp_data_store`: the event time (resolved against the
report's `insert_time`) and every grid coordinate (UTM 36N full or shortened,
ITM, WGS84), converted to WGS84 and written back as `geo` (SRID 4326).

The model reads the Hebrew; code checks what it returns. Full reference:
`docs/API.md` in the repository.
"""
_MODEL_ERRORS = {502: {"model": ErrorOut, "description": "The model failed (Hebrew detail)."}}


class Container:
    """Everything the routes need, built once from the settings."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.database = Database(settings)
        self.repository = ReportsRepository(self.database, settings)
        extractor = DetailExtractor(
            OpenAIJsonClient(settings),
            TimeResolver(settings.timezone, settings.max_lookback_days,
                         settings.max_lookahead_hours),
            settings.timezone,
        )
        self.service = ReportService(self.repository, extractor, settings.llm_max_concurrency)

    def startup(self) -> None:
        if self.settings.auto_migrate:
            try:
                self.repository.migrate()
            except Exception as exc:  # start anyway; /health reports it
                _log.error("migration failed: %s", exc)

    def shutdown(self) -> None:
        self.database.close()


def create_app(container: Optional[Container] = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        nonlocal container
        if container is None:
            settings = get_settings()
            logging.basicConfig(level=settings.log_level)
            container = Container(settings)
        container.startup()
        app.state.container = container
        yield
        container.shutdown()

    app = FastAPI(title="regional_history_detail_extractor", version="0.1.0",
                  description=_DESCRIPTION, lifespan=lifespan)

    @app.exception_handler(ExtractorError)
    async def _extractor_error(request: Request, exc: ExtractorError):
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    _routes(app)
    return app


def _routes(app: FastAPI) -> None:
    @app.get("/health", response_model=HealthOut, tags=["service"],
             summary="Database reachable, model configured")
    def health(request: Request):
        """Always 200; `database: false` when Postgres cannot be reached. Does
        not call the model."""
        c = request.app.state.container
        try:
            database = c.repository.ping()
        except Exception as exc:
            database = False
            _log.warning("health: database unreachable: %s", exc)
        return {"database": database, "model": c.settings.llm_model,
                "model_url": c.settings.llm_base_url}

    @app.post("/extract", response_model=ExtractTextOut, tags=["extract"],
              summary="Extract from free text (no database)", responses=_MODEL_ERRORS)
    def extract(body: ExtractRequest, request: Request):
        """Runs the extraction on any text. Reads and writes nothing, so it is
        the place to try a report or a prompt change. `mode` picks rules
        first (auto), rules only, or the model always. With `trace: true`
        the response also says how every value was reached (the UI uses this)."""
        c = request.app.state.container
        zone = ZoneInfo(c.settings.timezone)
        anchor = body.insert_time or datetime.now(zone).replace(second=0, microsecond=0)
        if anchor.tzinfo is not None:
            anchor = anchor.astimezone(zone).replace(tzinfo=None)
        return c.service.extract_text(body.content, anchor, body.trace, body.mode)

    @app.post("/reports/{report_id}/extract", response_model=ReportOut, tags=["extract"],
              summary="Extract one row and write it back",
              responses={404: {"model": ErrorOut, "description": "No row with that id."},
                         **_MODEL_ERRORS})
    def extract_report(report_id: int, request: Request, body: Optional[ReportRequest] = None):
        """Processes the row whatever its `extracted_at`. Writes `event_time`
        and `geo` where empty (or always, with `overwrite`), `extraction` and
        `extracted_at`. The body is optional."""
        body = body or ReportRequest()
        return request.app.state.container.service.extract_report(
            report_id, body.dry_run, body.overwrite, body.mode)

    @app.post("/batch", response_model=BatchOut, tags=["extract"],
              summary="Extract the next unprocessed rows")
    def batch(request: Request, body: Optional[BatchRequest] = None):
        """Rows with content and no `extracted_at` (all rows with `reprocess`),
        oldest `insert_time` first, up to `limit`. Rows run
        `RHX_LLM_MAX_CONCURRENCY` at a time. A failed row is listed with its
        error and not written; the response is still 200. With `mode` auto
        (default) most rows are settled by rules without the model; `mode`
        rules never calls it and leaves rows that need it pending
        (`deferred`). Synchronous: size `limit` to your HTTP client's timeout."""
        body = body or BatchRequest()
        return request.app.state.container.service.run_batch(
            body.limit, body.since, body.until, body.reprocess, body.dry_run, body.overwrite,
            body.mode)


app = create_app()

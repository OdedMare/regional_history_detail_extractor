"""FastAPI routes and the composition root.

    uvicorn app.main:app --host 0.0.0.0 --port 8000

| Route | Does |
|---|---|
| `GET /health` | database reachable, model configured |
| `POST /extract` | free text in, JSON out; touches no table |
| `POST /reports/{id}/extract` | one row: extract, write back (unless `dry_run`) |
| `POST /batch` | the next unprocessed rows (or a time range): extract, write back |
"""

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.bl.extractor import DetailExtractor
from app.bl.report_service import ReportService
from app.bl.time_resolver import TimeResolver
from app.config import Settings, get_settings
from app.dal.database import Database
from app.dal.llm import OpenAIJsonClient
from app.dal.reports_repository import ReportsRepository
from app.errors import ExtractorError

_log = logging.getLogger("rhx")


class ExtractRequest(BaseModel):
    content: str = Field(min_length=1)
    insert_time: Optional[datetime] = None
    """The anchor for relative times; naive local time. Defaults to now."""


class ReportRequest(BaseModel):
    dry_run: bool = False
    overwrite: bool = False


class BatchRequest(BaseModel):
    limit: int = Field(default=50, ge=1, le=1000)
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    reprocess: bool = False
    dry_run: bool = False
    overwrite: bool = False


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

    app = FastAPI(title="regional_history_detail_extractor", lifespan=lifespan)

    @app.exception_handler(ExtractorError)
    async def _extractor_error(request: Request, exc: ExtractorError):
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})

    @app.get("/health")
    def health(request: Request):
        c = request.app.state.container
        try:
            database = c.repository.ping()
        except Exception as exc:
            database = False
            _log.warning("health: database unreachable: %s", exc)
        return {"database": database, "model": c.settings.llm_model,
                "model_url": c.settings.llm_base_url}

    @app.post("/extract")
    def extract(body: ExtractRequest, request: Request):
        c = request.app.state.container
        zone = ZoneInfo(c.settings.timezone)
        anchor = body.insert_time or datetime.now(zone).replace(second=0, microsecond=0)
        if anchor.tzinfo is not None:
            anchor = anchor.astimezone(zone).replace(tzinfo=None)
        return c.service.extract_text(body.content, anchor)

    @app.post("/reports/{report_id}/extract")
    def extract_report(report_id: int, request: Request, body: Optional[ReportRequest] = None):
        body = body or ReportRequest()
        return request.app.state.container.service.extract_report(
            report_id, body.dry_run, body.overwrite)

    @app.post("/batch")
    def batch(request: Request, body: Optional[BatchRequest] = None):
        body = body or BatchRequest()
        return request.app.state.container.service.run_batch(
            body.limit, body.since, body.until, body.reprocess, body.dry_run, body.overwrite)

    return app


app = create_app()

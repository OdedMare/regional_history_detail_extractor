from datetime import datetime

from fastapi.testclient import TestClient

from app.bl.extractor import DetailExtractor
from app.bl.report_service import ReportService
from app.bl.time_resolver import TimeResolver
from app.config import Settings
from app.errors import ModelError
from app.main import create_app
from tests.fakes import FakeLLM

ROWS = {
    1: {"id": 1, "content": "ז.א בשעה 20:30 נ.צ 714103/594828", "reporter": "r",
        "origin_group": "g", "insert_time": datetime(2025, 1, 23, 21, 0)},
    2: {"id": 2, "content": "חזל\"ש", "reporter": "r", "origin_group": "g",
        "insert_time": datetime(2025, 1, 23, 22, 0)},
}


class FakeRepository:
    def __init__(self):
        self.saved = []

    def ping(self):
        return True

    def get(self, report_id):
        return ROWS.get(report_id)

    def pending(self, limit, since=None, until=None, reprocess=False):
        return list(ROWS.values())[:limit]

    def save(self, *args):
        self.saved.append(args)


class FakeContainer:
    def __init__(self, llm):
        self.settings = Settings(_env_file=None)
        self.repository = FakeRepository()
        self.service = ReportService(self.repository, DetailExtractor(llm, TimeResolver()), 2)

    def startup(self):
        pass

    def shutdown(self):
        pass


def _client(llm=None):
    container = FakeContainer(llm or FakeLLM({"event_time": None, "coordinates": []}))
    return TestClient(create_app(container)), container


def test_extract_free_text():
    client, _ = _client()
    with client:
        body = client.post("/extract", json={
            "content": "נ.צ 714103/594828", "insert_time": "2025-01-23T15:03"}).json()
    assert body["event_time"] == "2025-01-23T15:03"
    assert body["location"]["geo_wkt"].startswith("POINT")


def test_extract_report_writes_back():
    client, container = _client()
    with client:
        body = client.post("/reports/1/extract").json()
    assert body["saved"] is True and body["event_time"] == "2025-01-23T20:30"
    report_id, event_time, wkt, extraction, overwrite = container.repository.saved[0]
    assert report_id == 1 and event_time == datetime(2025, 1, 23, 20, 30)
    assert wkt.startswith("POINT") and overwrite is False


def test_dry_run_writes_nothing():
    client, container = _client()
    with client:
        assert client.post("/reports/1/extract", json={"dry_run": True}).json()["saved"] is False
    assert container.repository.saved == []


def test_missing_report_is_404():
    client, _ = _client()
    with client:
        response = client.post("/reports/99/extract")
    assert response.status_code == 404 and "לא נמצא" in response.json()["detail"]


def test_batch_reports_failures_without_saving():
    client, container = _client(FakeLLM(error=ModelError("המודל לא זמין")))
    with client:
        body = client.post("/batch", json={"limit": 10}).json()
    assert body["selected"] == 2 and body["failed"] == 2
    assert body["results"][0]["error"] == "המודל לא זמין"
    assert container.repository.saved == []


def test_health():
    client, _ = _client()
    with client:
        assert client.get("/health").json()["database"] is True


def test_committed_openapi_is_current():
    """docs/openapi.json is regenerated with: python -m app.export_openapi"""
    import json
    from pathlib import Path

    committed = json.loads(Path(__file__).parent.parent.joinpath("docs/openapi.json").read_text("utf-8"))
    assert committed == create_app().openapi()


def test_extract_with_trace():
    client, _ = _client()
    with client:
        body = client.post("/extract", json={
            "content": "נ.צ 714103/594828", "insert_time": "2025-01-23T15:03", "trace": True}).json()
    assert body["trace"]["coordinate_steps"][0]["kept"] is True
    assert body["trace"]["time_steps"]
    with client:
        plain = client.post("/extract", json={"content": "נ.צ 714103/594828"}).json()
    assert plain.get("trace") is None

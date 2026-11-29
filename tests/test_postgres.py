"""Against a real PostgreSQL + PostGIS. Skipped unless RHX_TEST_DATABASE_URL
is set; the test creates and drops its own schema."""

import os
from datetime import datetime

import pytest

from app.config import Settings
from app.dal.database import Database
from app.dal.reports_repository import ReportsRepository

URL = os.getenv("RHX_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="RHX_TEST_DATABASE_URL not set")
SCHEMA = "rhx_test_regional_history"


@pytest.fixture
def repository():
    settings = Settings(_env_file=None, database_url=URL, database_schema=SCHEMA)
    database = Database(settings)
    with database.connection() as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        conn.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCHEMA)
        conn.execute("CREATE SCHEMA %s" % SCHEMA)
        conn.execute(
            'CREATE TABLE %s.temp_data_store (content text, reporter text, '
            'insert_time timestamp, geo geometry(Geometry,4326), event_time timestamp, '
            'origin_group text, "Essence" text, "Sub-essence" text)' % SCHEMA)
        conn.execute(
            "INSERT INTO %s.temp_data_store (content, reporter, insert_time) VALUES "
            "('נ.צ 714103/594828', 'a', '2025-01-23 15:03'), "
            "('חזל\"ש', 'b', '2025-01-23 16:00'), ('', 'c', '2025-01-23 17:00')" % SCHEMA)
        conn.commit()
    repo = ReportsRepository(database, settings)
    repo.migrate()
    repo.migrate()  # idempotent
    yield repo, database
    with database.connection() as conn:
        conn.execute("DROP SCHEMA IF EXISTS %s CASCADE" % SCHEMA)
        conn.commit()
    database.close()


def test_migrate_numbers_existing_rows_and_pending_skips_empty(repository):
    repo, _ = repository
    rows = repo.pending(10)
    assert [r["reporter"] for r in rows] == ["a", "b"]
    assert all(isinstance(r["id"], int) for r in rows)


def test_save_fills_and_marks_processed(repository):
    repo, database = repository
    first = repo.pending(10)[0]
    repo.save(first["id"], datetime(2025, 1, 23, 14, 0),
              "MULTIPOINT((35.278 32.47), (35.2784 32.4687))", {"k": "ו"})
    row = repo.get(first["id"])
    assert row["event_time"] == datetime(2025, 1, 23, 14, 0)
    assert row["geo_wkt"].startswith("MULTIPOINT")
    assert row["extracted_at"] is not None
    assert [r["reporter"] for r in repo.pending(10)] == ["b"]
    assert len(repo.pending(10, reprocess=True)) == 2
    with database.connection() as conn:
        stored = conn.execute(
            "SELECT extraction->>'k' AS k, ST_SRID(geo) AS srid FROM temp_data_store "
            "WHERE id = %s", (first["id"],)).fetchone()
    assert stored == {"k": "ו", "srid": 4326}


def test_existing_values_kept_unless_overwrite(repository):
    repo, _ = repository
    first = repo.pending(10)[0]
    repo.save(first["id"], datetime(2025, 1, 23, 14, 0), "POINT(35.2 32.4)", {})
    repo.save(first["id"], datetime(2025, 1, 23, 9, 0), None, {})
    row = repo.get(first["id"])
    assert row["event_time"] == datetime(2025, 1, 23, 14, 0)
    assert row["geo_wkt"] == "POINT(35.2 32.4)"
    repo.save(first["id"], datetime(2025, 1, 23, 9, 0), None, {}, overwrite=True)
    row = repo.get(first["id"])
    assert row["event_time"] == datetime(2025, 1, 23, 9, 0)
    assert row["geo_wkt"] == "POINT(35.2 32.4)"  # no coordinates never clears geo


def test_since_until(repository):
    repo, _ = repository
    rows = repo.pending(10, since=datetime(2025, 1, 23, 15, 30))
    assert [r["reporter"] for r in rows] == ["b"]

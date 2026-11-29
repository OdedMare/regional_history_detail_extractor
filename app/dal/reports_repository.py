"""The only SQL owner: reads reports from `temp_data_store` and writes back.

`migrate()` adds three columns, idempotently, under an advisory lock so
replicas starting together do not race:

- `id BIGSERIAL` -- the table has no key; existing rows are numbered on add.
- `extracted_at timestamptz` -- set when a row was processed, so a row with
  no coordinates in it is not sent to the model again on every batch.
- `extraction jsonb` -- the full JSON result, kept beside the row.

`geo` and `event_time` are filled only where empty unless `overwrite`; a
result with no coordinates never clears a `geo` that is already there.
"""

import json
from datetime import datetime
from typing import List, Optional

from psycopg import sql

from app.config import Settings

_MIGRATION_LOCK = 0x52485844  # "RHXD"

_COLUMNS = sql.SQL(
    "id, content, reporter, insert_time, event_time, origin_group, "
    "ST_AsText(geo) AS geo_wkt, extracted_at"
)


class ReportsRepository:
    def __init__(self, database, settings: Settings):
        self._db = database
        self._table = sql.Identifier(settings.database_schema, settings.database_table)
        self._index = sql.Identifier(settings.database_table + "_rhx_pending_idx")
        self._id_index = sql.Identifier(settings.database_table + "_rhx_id_idx")

    def migrate(self) -> None:
        with self._db.connection() as conn:
            conn.execute("SELECT pg_advisory_lock(%s)", (_MIGRATION_LOCK,))
            try:
                for statement in (
                    "ALTER TABLE {t} ADD COLUMN IF NOT EXISTS id BIGSERIAL",
                    "CREATE UNIQUE INDEX IF NOT EXISTS {id_idx} ON {t} (id)",
                    "ALTER TABLE {t} ADD COLUMN IF NOT EXISTS extracted_at timestamptz",
                    "ALTER TABLE {t} ADD COLUMN IF NOT EXISTS extraction jsonb",
                    "CREATE INDEX IF NOT EXISTS {idx} ON {t} (insert_time)"
                    " WHERE extracted_at IS NULL",
                ):
                    conn.execute(sql.SQL(statement).format(
                        t=self._table, idx=self._index, id_idx=self._id_index))
                    conn.commit()
            finally:
                conn.execute("SELECT pg_advisory_unlock(%s)", (_MIGRATION_LOCK,))
                conn.commit()

    def ping(self) -> bool:
        with self._db.connection() as conn:
            return conn.execute("SELECT 1 AS ok").fetchone()["ok"] == 1

    def get(self, report_id: int) -> Optional[dict]:
        query = sql.SQL("SELECT {c} FROM {t} WHERE id = %s").format(c=_COLUMNS, t=self._table)
        with self._db.connection() as conn:
            return conn.execute(query, (report_id,)).fetchone()

    def pending(self, limit: int, since: Optional[datetime] = None,
                until: Optional[datetime] = None, reprocess: bool = False) -> List[dict]:
        """Rows to process, oldest first. `reprocess` includes processed rows."""
        where = [sql.SQL("content IS NOT NULL"), sql.SQL("btrim(content) <> ''")]
        params: list = []
        if not reprocess:
            where.append(sql.SQL("extracted_at IS NULL"))
        if since is not None:
            where.append(sql.SQL("insert_time >= %s"))
            params.append(since)
        if until is not None:
            where.append(sql.SQL("insert_time < %s"))
            params.append(until)
        query = sql.SQL(
            "SELECT {c} FROM {t} WHERE {w} ORDER BY insert_time NULLS LAST, id LIMIT %s"
        ).format(c=_COLUMNS, t=self._table, w=sql.SQL(" AND ").join(where))
        with self._db.connection() as conn:
            return conn.execute(query, params + [limit]).fetchall()

    def save(self, report_id: int, event_time: Optional[datetime],
             geo_wkt: Optional[str], extraction: dict, overwrite: bool = False) -> None:
        query = sql.SQL(
            "UPDATE {t} SET "
            "event_time = CASE WHEN (%(overwrite)s OR event_time IS NULL)"
            " AND %(event_time)s::timestamp IS NOT NULL"
            " THEN %(event_time)s::timestamp ELSE event_time END, "
            "geo = CASE WHEN (%(overwrite)s OR geo IS NULL) AND %(wkt)s::text IS NOT NULL"
            " THEN ST_GeomFromText(%(wkt)s::text, 4326) ELSE geo END, "
            "extracted_at = now(), extraction = %(extraction)s::jsonb "
            "WHERE id = %(id)s"
        ).format(t=self._table)
        with self._db.connection() as conn:
            conn.execute(query, {
                "overwrite": overwrite, "event_time": event_time, "wkt": geo_wkt,
                "extraction": json.dumps(extraction, ensure_ascii=False), "id": report_id,
            })
            conn.commit()

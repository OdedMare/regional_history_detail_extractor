"""Pooled PostgreSQL connections (psycopg 3 + psycopg_pool, as in PakashAgent).

`search_path` is set once per pooled connection in `configure`, not per
query. Explicit host/port/user/password/name settings override the same part
of the URL. The pool opens lazily so the service starts while the database
is still coming up; `/health` is what reports it.
"""

import threading
from typing import Optional

from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import Settings

_POOL_TIMEOUT_SECONDS = 30


class Database:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._pool: Optional[ConnectionPool] = None
        self._lock = threading.Lock()

    def connection(self):
        """`with db.connection() as conn:` -- commits on a clean exit."""
        return self._get_pool().connection()

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None

    def _get_pool(self) -> ConnectionPool:
        if self._pool is None:
            with self._lock:
                if self._pool is None:
                    self._pool = self._build_pool()
        return self._pool

    def _build_pool(self) -> ConnectionPool:
        settings = self._settings
        return ConnectionPool(
            conninfo=settings.database_url,
            kwargs=dict(row_factory=dict_row, **credentials(settings)),
            min_size=1,
            max_size=max(2, settings.database_pool_size),
            timeout=_POOL_TIMEOUT_SECONDS,
            configure=_search_path(settings.database_schema),
            open=True,
        )


def credentials(settings: Settings) -> dict:
    """Only the parts that are set, so the URL keeps the rest."""
    parts = {
        "user": settings.database_user,
        "password": settings.database_password,
        "host": settings.database_host,
        "port": settings.database_port,
        "dbname": settings.database_name,
    }
    return {key: value for key, value in parts.items() if value not in (None, "")}


def _search_path(schema: str):
    if not schema:
        return None

    def configure(connection):
        connection.execute(
            sql.SQL("SET search_path TO {}, public").format(sql.Identifier(schema))
        )
        connection.commit()

    return configure

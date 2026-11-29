"""Reports from the table through the extractor and back.

A row whose model call fails is reported with its error and NOT written, so
the next batch tries it again; one failure never stops the batch. Completions
run `llm_max_concurrency` at a time.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Optional

from app.errors import ExtractorError, NotFoundError

_log = logging.getLogger("rhx.reports")


class ReportService:
    def __init__(self, repository, extractor, concurrency: int = 4):
        self._repository = repository
        self._extractor = extractor
        self._concurrency = max(1, concurrency)

    def extract_text(self, content: str, insert_time: Optional[datetime],
                     trace: bool = False) -> dict:
        """Free text, nothing read or written."""
        return self._extractor.extract(content, insert_time, trace)

    def extract_report(self, report_id: int, dry_run: bool = False,
                       overwrite: bool = False) -> dict:
        row = self._repository.get(report_id)
        if row is None:
            raise NotFoundError("דיווח %s לא נמצא" % report_id)
        return self._process(row, dry_run, overwrite)

    def run_batch(self, limit: int = 50, since: Optional[datetime] = None,
                  until: Optional[datetime] = None, reprocess: bool = False,
                  dry_run: bool = False, overwrite: bool = False) -> dict:
        rows = self._repository.pending(limit, since, until, reprocess)
        with ThreadPoolExecutor(max_workers=self._concurrency) as pool:
            results = list(pool.map(
                lambda row: self._safe_process(row, dry_run, overwrite), rows,
            ))
        failed = sum(1 for result in results if "error" in result)
        return {
            "selected": len(rows), "succeeded": len(rows) - failed, "failed": failed,
            "dry_run": dry_run, "results": results,
        }

    def _safe_process(self, row: dict, dry_run: bool, overwrite: bool) -> dict:
        try:
            return self._process(row, dry_run, overwrite)
        except ExtractorError as exc:
            _log.warning("report %s failed: %s", row["id"], type(exc).__name__)
            return {"id": row["id"], "error": str(exc)}
        except Exception as exc:  # one bad row must not sink the batch
            _log.exception("report %s failed unexpectedly", row["id"])
            return {"id": row["id"], "error": "%s: %s" % (type(exc).__name__, exc)}

    def _process(self, row: dict, dry_run: bool, overwrite: bool) -> dict:
        result = self._extractor.extract(row["content"], row["insert_time"])
        result = {"id": row["id"], "reporter": row.get("reporter"),
                  "origin_group": row.get("origin_group"), **result}
        if not dry_run:
            event_time = result["time"]["value"]
            self._repository.save(
                row["id"],
                datetime.fromisoformat(event_time) if event_time else None,
                result["location"]["geo_wkt"], result, overwrite,
            )
        result["saved"] = not dry_run
        return result

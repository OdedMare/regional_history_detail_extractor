"""Reports from the table through the extractor and back.

A row whose model call fails is reported with its error and NOT written, so
the next batch tries it again; one failure never stops the batch. A row that
needs the model under mode=rules is not written either (`deferred`). Rows run
`llm_max_concurrency` at a time.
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
                     trace: bool = False, mode: str = "auto") -> dict:
        """Free text, nothing read or written."""
        return self._extractor.extract(content, insert_time, trace, mode)

    def extract_report(self, report_id: int, dry_run: bool = False,
                       overwrite: bool = False, mode: str = "auto") -> dict:
        row = self._repository.get(report_id)
        if row is None:
            raise NotFoundError("דיווח %s לא נמצא" % report_id)
        return self._process(row, dry_run, overwrite, mode)

    def run_batch(self, limit: int = 50, since: Optional[datetime] = None,
                  until: Optional[datetime] = None, reprocess: bool = False,
                  dry_run: bool = False, overwrite: bool = False, mode: str = "auto") -> dict:
        rows = self._repository.pending(limit, since, until, reprocess)
        with ThreadPoolExecutor(max_workers=self._concurrency) as pool:
            results = list(pool.map(
                lambda row: self._safe_process(row, dry_run, overwrite, mode), rows,
            ))
        failed = sum(1 for result in results if "error" in result)
        done = [result for result in results if "error" not in result]
        return {
            "selected": len(rows), "succeeded": len(rows) - failed, "failed": failed,
            "deferred": sum(1 for r in done if r["needs_model"]),
            "by_rules": sum(1 for r in done if r["method"] == "rules" and not r["needs_model"]),
            "by_model": sum(1 for r in done if r["method"] == "model"),
            "dry_run": dry_run, "results": results,
        }

    def _safe_process(self, row: dict, dry_run: bool, overwrite: bool, mode: str) -> dict:
        try:
            return self._process(row, dry_run, overwrite, mode)
        except ExtractorError as exc:
            _log.warning("report %s failed: %s", row["id"], type(exc).__name__)
            return {"id": row["id"], "error": str(exc)}
        except Exception as exc:  # one bad row must not sink the batch
            _log.exception("report %s failed unexpectedly", row["id"])
            return {"id": row["id"], "error": "%s: %s" % (type(exc).__name__, exc)}

    def _process(self, row: dict, dry_run: bool, overwrite: bool, mode: str = "auto") -> dict:
        result = self._extractor.extract(row["content"], row["insert_time"], mode=mode)
        result = {"id": row["id"], "reporter": row.get("reporter"),
                  "origin_group": row.get("origin_group"), **result}
        # A report that needs the model and did not get it (mode=rules) is not
        # written: it stays pending, and no fallback time enters the table (R18).
        write = not dry_run and not result["needs_model"]
        if write:
            event_time = result["time"]["value"]
            self._repository.save(
                row["id"],
                datetime.fromisoformat(event_time) if event_time else None,
                result["location"]["geo_wkt"], result, overwrite,
            )
        result["saved"] = write
        return result

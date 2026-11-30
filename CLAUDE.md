# regional_history_detail_extractor

Read this before changing anything. User docs: [README.md](README.md).
API reference: [docs/API.md](docs/API.md). Reasons: [docs/DECISIONS.md](docs/DECISIONS.md) (R1…).

## Purpose

Read Hebrew operational reports from `regional_history.temp_data_store`
(database `spear`), extract the event time and the coordinates, return JSON
per report, and write `event_time`, `geo` (SRID 4326), `extraction` and
`extracted_at` back.

## Commands

```bash
pip install -e '.[dev]'
python -m pytest -q                                   # no services needed
RHX_TEST_DATABASE_URL=postgresql://... python -m pytest -q tests/test_postgres.py   # PostGIS
python -m app.export_openapi                          # after any route/contract change
python -m app.measure_rules export.txt                # after any change to bl/rules/
uvicorn app.main:app --reload
cd ui && npm install && npm run dev                   # the UI on :3000
cd ui && npm test && npm run typecheck && npm run lint
```

Python 3.11+. Settings: `app/config.py`, `RHX_` prefix, `OPENAI_API_KEY` unprefixed.

## Architecture

Business logic in `app/bl/` (no SQL, no HTTP); data access in `app/dal/`
(no decisions). `app/main.py` is the only place they are wired together
(`Container`).

| Path | Owns |
|---|---|
| `app/main.py` | Routes, `Container` (composition root), the error handler |
| `app/contracts.py` | Request/response models: what `/docs` publishes |
| `app/config.py` | `Settings` |
| `app/errors.py` | `ExtractorError` and subclasses, each with an HTTP status; Hebrew messages |
| `app/export_openapi.py` | Writes `docs/openapi.json` |
| `app/bl/` | Extraction. See [app/bl/CLAUDE.md](app/bl/CLAUDE.md) |
| `app/dal/` | Postgres and the model. See [app/dal/CLAUDE.md](app/dal/CLAUDE.md) |
| `tests/` | See [tests/CLAUDE.md](tests/CLAUDE.md) |
| `ui/` | The web page (Next.js, TypeScript). See [ui/CLAUDE.md](ui/CLAUDE.md) |

Request flow: route → `ReportService` → `DetailExtractor` → `rules.run`
(no model); only if it escalates, the model call, then `TimeResolver` and
`coordinate_selection` → `ReportsRepository.save` (skipped when
`needs_model`).

## Locked rules

- **Rules first; the model only on doubt** (R18). `bl/rules/` settles a
  report or names why it cannot (`escalated_because`). It never guesses a
  relative time, picks between clocks, or reads an unfamiliar notation:
  those escalate. `TIME_WORDS` errs wide. Under `mode: "rules"` a report
  that needs the model is never written.
- **The model reads; code decides** (R1). Nothing the model returns is
  written without a check in `bl/`: coordinates must have their digits in the
  report, times must fall in the window around `insert_time`.
- **Coordinates are never converted by the model** (R16). It returns the
  parts of what is written; pyproj in `bl/coordinates/` converts. A new
  notation is taught in the prompt's table, with an example, and a test in
  `tests/test_model_coordinates.py`; it gets a regex in `coordinates/scan.py`
  only if it is common enough to need the safety net.
- **Areas are in `bl/coordinates/areas.py`** (R17): the core and the four
  neighbours. Nothing else holds a bounding box.
- **The text is always scanned for coordinates**, model or not (R2).
- **A failed row is not written** (R10). Never set `extracted_at` on failure.
- **Fill, don't overwrite; never clear** (R9). `geo`/`event_time` only where
  NULL unless `overwrite`; no coordinates never clears `geo`.
- **SQL lives in `dal/reports_repository.py` and nowhere else.** `bl/`
  never imports `psycopg`. Identifiers go through `psycopg.sql.Identifier`.
- **Never log report content, prompts or replies.** Counts, ids, timings.
- **Errors returned to callers are Hebrew**; `warnings` in results are English.
- **`docs/openapi.json` is generated**, never edited by hand; a test fails
  while it is stale. `docs/API.md` is hand-written: update it with any
  change to a route, a field, a status code or the write-back.
- **`trace` is never stored** (R14) and only `/extract` returns it. Its step
  texts are Hebrew, for people; `ui/` renders them and parses nothing but
  the leading ✓ / ✗ / ←.
- **A contract change touches four places**: `app/contracts.py`,
  `docs/openapi.json` (regenerate), `docs/API.md`, `ui/src/types.ts`.
- **Times are naive local times** in `RHX_TIMEZONE`, as the table stores them.

## Size rules

No file over 300 lines, no function over 50. A concern that outgrows a file
becomes a package whose `__init__.py` re-exports its public names and
whose docstring has a table of which module owns what.

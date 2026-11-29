# regional_history_detail_extractor

Reads Hebrew operational reports from `regional_history.temp_data_store`,
extracts the event time and the coordinates, returns JSON per report and
writes `event_time`, `geo` (SRID 4326) and `extraction` back.

```bash
pip install -e '.[dev]'
python -m pytest -q
RHX_TEST_DATABASE_URL=postgresql://... python -m pytest tests/test_postgres.py  # needs PostGIS
uvicorn app.main:app --reload
```

## Layout

- `app/config.py` -- settings (`RHX_` prefix; `OPENAI_API_KEY` unprefixed).
- `app/dal/llm/` -- the OpenAI-compatible JSON client and its degradation
  ladder, ported from PakashAgent's `backend/app/dal/llm/`.
- `app/dal/database.py` -- psycopg 3 pool; `search_path` set per connection.
- `app/dal/reports_repository.py` -- the only SQL owner; `migrate()` adds
  `id`, `extracted_at`, `extraction`.
- `app/bl/coordinates.py` -- grid detection and conversion. No model.
- `app/bl/time_resolver.py` -- checks the model's time against `insert_time`.
- `app/bl/extractor.py` -- one report: model reply + the two checks above.
- `app/bl/report_service.py` -- one row / a batch, with write-back.
- `app/bl/prompts/extract.md` -- the prompt.
- `app/main.py` -- FastAPI routes and the composition root.

## Rules

- **The model reads; code decides.** A coordinate is kept only if its digits
  are in the report; a time only if it falls in the window around
  `insert_time`. Coordinates are converted by pyproj, never by the model.
- **Coordinates are scanned from the text even if the model misses them.**
- **A failed row is not written**, so the next batch retries it.
- **`geo` and `event_time` are filled only where empty** unless `overwrite`;
  no coordinates never clears an existing `geo`.
- Never log prompts, replies or report content -- counts and timings only.
- Errors returned to callers are Hebrew (`app/errors.py`).
- No file over 300 lines, no function over 50.

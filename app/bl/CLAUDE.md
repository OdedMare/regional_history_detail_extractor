# Business logic (`app/bl/`)

Decides what a report says. No SQL, no HTTP, no `psycopg`.

| File | Owns |
|---|---|
| `extractor.py` | `DetailExtractor.extract(content, insert_time, trace, mode)`: the rules, then -- only if they escalate, or `mode="model"` -- one model call and the checks below. Sets `method`, `escalated_because`, `needs_model` |
| `rules/` | **No model** (R18). `time_rules.py` (no time words → `insert_time`, one clock → that clock, a stated date with one clock → that date (R19); `TIME_WORDS`), `coordinate_hints.py` (coordinate-like text the scan did not explain), `escalation.py` (`Escalation(code, evidence)`), `run()` |
| `clock.py` | Explicit clocks ("בשעה 20:30", "2030", "20:30") and the anchor-day rule, shared by `rules/` and `time_resolver.py` |
| `model_schema.py` | `SCHEMA` (what the model must return) and `load_prompt()` |
| `coordinates/` | **No model.** `areas.py` (core + neighbours), `grids.py` (UTM by zone, shortened UTM, ITM → WGS84), `choice.py` (which reading wins), `scan.py` (the regex safety net, `explain`, WKT) |
| `model_coordinates.py` | `check(item, content)`: one coordinate the model split into parts, verified against the report and converted |
| `coordinate_selection.py` | `select(content, model_coordinates)`: the text scan plus the model's list, checked; returns coordinates, warnings and the trace steps |
| `time_resolver.py` | `TimeResolver.resolve`: accept the model's time or fall back (`text` → `text_clock` → `insert_time` → `none`) |
| `report_service.py` | One row / a batch: extract, write back through the repository, collect per-row errors |
| `prompts/extract.md` | The system prompt |

## Rules

- **`coordinates/` is pure.** Regex and pyproj; testable without a model or
  a database. Grid ranges live in `grids.py`, areas in `areas.py`, the
  tie-break in `choice.py`, and only there.
- **A model coordinate is verified before it is converted**
  (`model_coordinates.check`): `raw` in the report, every digit it used in
  `raw`. Never relax either: they are what stops an invented or "completed"
  coordinate.
- **A coordinate from the model goes through `find_coordinates` and
  `digits_in`.** Never append a model coordinate without both.
- **The time window is the check on the model's time.** Do not widen it to
  let a bad reading through; widen it only through settings
  (`RHX_MAX_LOOKBACK_DAYS`, `RHX_MAX_LOOKAHEAD_HOURS`).
- **The clock fallback requires `בשעה`/`בשעות`/`שעה` or a colon.** A bare
  `ב-1500` is metres as often as a time. One definition, in `clock.py`.
- **The rules escalate rather than guess** (R18). A new time word goes into
  `rules/time_rules.TIME_WORDS` with a test in `tests/test_rules.py`; a
  new coordinate hint into `rules/coordinate_hints._HINTS`, likewise. A
  rule that would resolve a relative time itself is a design change: it
  needs a decision, not just a regex.
- **A false alarm is cheap, a miss is not.** Narrow a pattern only for a
  measured false positive (as `תמנ"צ`/`טנ"צ` for the נ"צ marker), and keep
  the measurement in the test.
- **The prompt and `SCHEMA` (`model_schema.py`) change together.** A field added to one is
  added to the other, to `contracts.py`, to `docs/API.md`, and to a test.
- **A prompt change is a behaviour change.** Test it on real reports with
  `POST /extract` or `/batch` with `dry_run` before re-running a batch with
  `overwrite`.
- **`report_service` catches per row.** An exception in one row becomes
  `{"id", "error"}`; it must never abort the batch or write the row.
- Result dicts are the response shape: keep them in step with
  `app/contracts.py` (FastAPI validates every response against it).
- **Trace steps are written where the decision is made** (`TimeResolver`,
  `coordinate_selection`), never reconstructed afterwards, so the trace
  cannot disagree with the result. A new decision gets a step.

# regional_history_detail_extractor

A service that reads Hebrew operational reports from
`spear.regional_history.temp_data_store`, works out **when** each reported
event happened and **where** (grid coordinates and the place named in
words), returns one JSON object per report, and writes the result back to
the table: `event_time`, `geo` (PostGIS, SRID 4326) and the full JSON.

**Rules first, the model only when needed.** Cheap rules settle most
reports with no model call: on the sample of 4,370 real reports, 97.5%.
The model is called only for what the rules cannot settle (a relative time
such as "אמש", several clocks, coordinate-like text the scan did not read),
and the result says which path was taken and why.

> שירות שמחלץ מדיווחים מבצעיים את זמן האירוע (גם משעה ותאריך, גם מביטויים
> כמו "אמש" ו"לפני כשעה") ואת הנ"צ (UTM מלא ומקוצר, רשת ישראל, מעלות),
> מחזיר JSON לכל דיווח וכותב `event_time` ו-`geo` בחזרה לטבלה. קודם חוקים
> זולים; המודל נקרא רק כשהם לא מספיקים.

It is built on the same stack and connection code as **PakashAgent**:
`psycopg` 3 with `psycopg_pool`, the `openai` SDK against any
OpenAI-compatible server (Ollama, vLLM, OpenAI), `pydantic-settings` and
FastAPI. The one addition is `pyproj`, for grid → WGS84 conversion.

- [What it does](#what-it-does)
- [Quick start](#quick-start)
- [The UI](#the-ui)
- [Configuration](#configuration)
- [API](#api)
- [How extraction works](#how-extraction-works)
- [The database](#the-database)
- [Development](#development)
- [Operations](#operations)
- [Limitations](#limitations)

Full API reference: [`docs/API.md`](docs/API.md). Design decisions:
[`docs/DECISIONS.md`](docs/DECISIONS.md).

---

## What it does

Input: a row of `temp_data_store`.

```
content     *שומרון-* ז.א בשעה 20:30 סמוך ליצהר, נ.צ 714103/594828, א.נ.א.נ.
insert_time 2025-01-23 21:00
```

Output (abridged). One clock and a coordinate the scan reads: the rules
settle it, and the model is not called:

```json
{
  "id": 1,
  "event_time": "2025-01-23T20:30",
  "time": {"source": "text_clock", "expression": "בשעה 20:30", "precision": "minute"},
  "location": {
    "coordinates": [{"raw": "714103/594828", "grid": "UTM36N_SHORT",
                     "lat": 32.470077, "lon": 35.278156, "area": "core"}],
    "geo_wkt": "POINT(35.2781560 32.4700770)",
    "location_text": null
  },
  "method": "rules",
  "escalated_because": [],
  "needs_model": false,
  "warnings": [],
  "saved": true
}
```

A report with "אמש" instead goes to the model: `"method": "model"`,
`"escalated_because": [{"code": "relative_time", "evidence": "אמש"}]`, and
`location_text` and `reasoning` are filled.

The table afterwards: `event_time = 2025-01-23 20:30`,
`geo = POINT(35.278156 32.470077)` (SRID 4326), `extraction = {…}`,
`extracted_at = now()`.

```mermaid
flowchart LR
    T[(temp_data_store)] -->|content, insert_time| RU[rules/<br/>clock, time words,<br/>coordinate scan + hints]
    RU -->|nothing doubtful| R[JSON result<br/>method: rules]
    RU -->|escalated_because| E[DetailExtractor<br/>model path]
    E -->|prompt + anchor| M[LLM<br/>OpenAI-compatible]
    M -->|event_time, coordinates,<br/>location_text| E
    E --> TR[TimeResolver<br/>window check, fallbacks]
    E --> C[coordinates/ + model_coordinates.py<br/>check, convert, choose]
    TR --> R2[JSON result<br/>method: model]
    C --> R2
    R -->|event_time, geo,<br/>extraction, extracted_at| T
    R2 --> T
```

---

## Quick start

Requirements: Python 3.11+, PostgreSQL with PostGIS (the `geo` column is
`geometry(Geometry,4326)`), and an OpenAI-compatible model server.

```bash
git clone https://github.com/OdedMare/regional_history_detail_extractor
cd regional_history_detail_extractor
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'

cp .env.example .env
# edit: RHX_DATABASE_URL / USER / PASSWORD, RHX_LLM_BASE_URL, RHX_LLM_MODEL

uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then:

```bash
curl -s localhost:8000/health
# try one report, nothing written:
curl -s localhost:8000/extract -H 'content-type: application/json' \
     -d '{"content": "ז.א בשעה 20:30 נ.צ 714103/594828", "insert_time": "2025-01-23T21:00"}'
# a first batch from the table, nothing written:
curl -s localhost:8000/batch -H 'content-type: application/json' -d '{"limit": 20, "dry_run": true}'
# for real:
curl -s localhost:8000/batch -H 'content-type: application/json' -d '{"limit": 100}'
```

Swagger UI is at `http://localhost:8000/docs`.

### Docker

```bash
docker build -t regional-history-extractor .
docker run --rm --env-file .env -p 8000:8000 regional-history-extractor
```

From inside a container, a model or database on the host is
`host.docker.internal`, not `localhost`.

---

## The UI

`ui/` is a small web page for one report at a time: paste a report and see
the extraction and how it was reached. It is Next.js + React + TypeScript +
plain CSS, the same stack and tokens as PakashAgent's frontend, but a
single page. It calls `POST /extract` with `trace: true`, so it **never
writes to the table**.

```bash
cd ui
npm install
npm run dev            # http://localhost:3000, proxies /api/* to the service on :8000
# another service address:
BACKEND_URL=http://10.0.0.5:8000 npm run dev
```

What it shows:

- **The input.** A report, or a whole line pasted from a WhatsApp export
  (`23.1.2025, 15:03 - sender: …`). The insert time and sender are read from
  the line and the prefix is removed. Ctrl+Enter runs it; "דוגמה" fills a
  sample.
- **מתי / איפה.** The event time with its weekday, where it came from and
  how exact it is; the place, each coordinate with its grid and lat/lon (with
  copy buttons), and the WKT.
- **The report, marked.** The words the time, the coordinates and the place
  were read from, highlighted.
- **מה נזרק.** The warnings.
- **תהליך המחשבה.**
  1. The anchor.
  2. Rules or model, and why (each reason with the words that caused it).
  3. What the model understood, if it was called: its own explanation, its
     internal thinking if the server returns it, the raw reply before any
     check, the model, the output mode, tokens and seconds.
  4. The time checks, each marked ✓ / ✗ / ←.
  5. Every coordinate: found by the scan or by the model, kept or dropped
     and why, and a table of every grid reading tried, with the chosen one
     marked.
  6. The exact prompt, when the model was called.
- **The JSON** the service returns, as it would be stored.
- **The mode** (אוטומטי / חוקים בלבד / מודל תמיד) and a banner saying
  which path settled the report: "חולץ בחוקים, בלי מודל", "חולץ במודל"
  with the reasons, or, under rules only, that the report needs the model.

Light and dark follow the system and can be toggled. The dot in the header
is the service's `/health`: green means the service and database are up,
amber means the database is down, red means the service is unreachable.

Production: `cd ui && npm run build && npm start`, or the `ui` service in
[`docker-compose.yml`](docker-compose.yml). `BACKEND_URL` is baked in at
build time (Next serializes the proxy into the build), as in PakashAgent.

```bash
docker compose up --build          # api on :8000, ui on :3000
```

---

## Configuration

Settings come from environment variables or a `.env` file in the working
directory. Every name is prefixed `RHX_` except `OPENAI_API_KEY`, which is
read unprefixed, as the OpenAI SDK expects (and as in PakashAgent).
See [`.env.example`](.env.example).

### Model

| Variable | Default | Meaning |
|---|---|---|
| `RHX_LLM_BASE_URL` | `http://localhost:11434/v1` | OpenAI-compatible endpoint. A pasted `…/chat/completions` is trimmed |
| `RHX_LLM_MODEL` | `gemma3:27b` | Model id as the server names it |
| `OPENAI_API_KEY` | empty | Leave empty for local servers; a placeholder is sent |
| `RHX_LLM_TIMEOUT_SECONDS` | `300` | Read ceiling of one completion. `0` = none (connecting stays bounded at 30 s) |
| `RHX_LLM_REASONING_EFFORT` | empty | `off`/`low`/`medium`/`high` for reasoning models. Sent as `reasoning_effort` (gpt-oss, o-series) or `chat_template_kwargs.enable_thinking` (Qwen3). Empty sends nothing |
| `RHX_LLM_MAX_CONCURRENCY` | `4` | Rows in flight during a batch. Ollama: 1–2. vLLM/TGI: 16+ |

The model server's TLS certificate is not verified, as in PakashAgent,
because the deployment's model servers use internal certificates.

### Database

| Variable | Default | Meaning |
|---|---|---|
| `RHX_DATABASE_URL` | `postgresql://localhost:5432/spear` | `jdbc:postgresql://…` is accepted |
| `RHX_DATABASE_USER` / `_PASSWORD` / `_HOST` / `_PORT` / `_NAME` | empty | Each overrides the same part of the URL |
| `RHX_DATABASE_SCHEMA` | `regional_history` | Also set as `search_path` on every connection |
| `RHX_DATABASE_TABLE` | `temp_data_store` | |
| `RHX_DATABASE_POOL_SIZE` | `8` | Pooled connections. Keep ≥ `RHX_LLM_MAX_CONCURRENCY` + 2 |
| `RHX_AUTO_MIGRATE` | `true` | Add `id`, `extracted_at`, `extraction` on startup (see [The database](#the-database)) |

### Extraction

| Variable | Default | Meaning |
|---|---|---|
| `RHX_TIMEZONE` | `Asia/Jerusalem` | The zone `insert_time`/`event_time` are written in |
| `RHX_MAX_LOOKBACK_DAYS` | `14` | A model time earlier than `insert_time` minus this is rejected |
| `RHX_MAX_LOOKAHEAD_HOURS` | `24` | A model time later than `insert_time` plus this is rejected |
| `RHX_LOG_LEVEL` | `INFO` | |

---

## API

| Method | Path | Does |
|---|---|---|
| `GET` | `/health` | Database reachable? Which model? |
| `POST` | `/extract` | Free text in, JSON out. Touches no table (`mode`, `trace`) |
| `POST` | `/reports/{id}/extract` | One row: extract and write back (`mode`, `dry_run`, `overwrite`) |
| `POST` | `/batch` | Next unprocessed rows: extract and write back (`mode`, `limit`, `since`, `until`, `reprocess`, `dry_run`, `overwrite`); counts `by_rules`, `by_model`, `deferred` |

Every extraction takes `mode`: `auto` (default: rules first, the model when
needed), `rules` (never the model; a report that needs it is not written and
stays pending), or `model` (always the model).

Every field, status code and example is in [`docs/API.md`](docs/API.md).
The OpenAPI schema is served at `/openapi.json` and committed as
[`docs/openapi.json`](docs/openapi.json).

---

## How extraction works

### Rules first, the model when needed

`app/bl/rules/` runs on every report and calls no model. It settles:

| In the report | Result |
|---|---|
| No time words at all (most reports) | `event_time = insert_time`, `source: "insert_time"` |
| Exactly one distinct clock (`בשעה 20:30`, `בשעה 2030`, `20:30`) | that clock on the anchor's day, or the day before if later than the anchor; `source: "text_clock"` |
| Coordinates the regex scan reads | as on the model path (same `coordinates/` code) |

It sends the report to the model, recording each reason in
`escalated_because`, when it finds:

| `code` | When | Example `evidence` |
|---|---|---|
| `relative_time` | a relative or part-of-day expression, a date, a weekday, a clock in words | `אמש`, `לפני כשעה`, `בשעות ה`, `23.01`, `ביום שני`, `מחר` |
| `several_clocks` | more than one distinct clock: which one is the event is a judgement | `בשעה 20:30, בשעה 21:15` |
| `coordinate_hint` | coordinate-like text the scan did not read: 6–7 digits, `°`, a standalone `נ"צ`/`נקודת ציון`, `N36`/`36N`/`UTM`/`ITM`, decimal degrees | `33°16'48"N` |
| `ambiguous_coordinate` | a coordinate the scan read, but with another reading in an area | `219000/626000` |
| `forced` | `mode: "model"` | `mode=model` |

The time vocabulary is deliberately wide (`TIME_WORDS` in
`app/bl/rules/time_rules.py`): a false alarm costs one model call, a miss
writes `insert_time` for an event that happened at another time.
Abbreviations that contain נ"צ (`תמנ"צ`, `טנ"צ`) and words like `נציג`
are not coordinate hints.

On the rules path `location_text` and `reasoning` are null: the place in
words needs the model. On the sample of 4,370 real reports:

| | Reports |
|---|---|
| Settled by rules | 4,262 (97.5%): 4,181 with no time words, 81 with one clock |
| Sent to the model | 108: 96 relative time, 12 several clocks |

**Modes.** `auto` is the above. `rules` never calls the model: a report
that needs it comes back with `needs_model: true` and is **not written**,
so it stays pending, and no fallback time enters the table. `model` always
calls the model (the behaviour before this path existed).

**A model failure** writes nothing for that row (R10); rows the rules
settle are still written, so a batch keeps going while the model is down.

### Time (on the model path)

The model resolves every kind of expression against the report's
`insert_time` (given to it with the Hebrew weekday):

| Kind | Examples |
|---|---|
| Clock | `בשעה 20:30`, `בשעה 2030`, `שמונה וחצי בערב`, `רבע לתשע` |
| Date | `23.01`, `23/1`, `23.1.25` (day.month) |
| Relative | `לפני כשעה`, `לפני 4 שעות`, `לפני יומיים` |
| Day words | `היום`, `אתמול`, `שלשום`, `אמש`, `הלילה`, `ביום שני` |
| Part of day | `בשעות הבוקר` 08:00, `בצהריים` 12:00, `אחה"צ` 15:00, `בערב` 19:00, `בלילה` 23:00 |

`app/bl/time_resolver.py` then:

1. keeps the model's time if it is ISO 8601 and within
   [`insert_time − 14 d`, `insert_time + 24 h`] → `source: "text"`;
2. otherwise takes an explicit `בשעה HH:MM` / `HH:MM` from the text, on the
   anchor's day (the day before if it would be over an hour after the
   anchor) → `source: "text_clock"`;
3. otherwise uses `insert_time` itself → `source: "insert_time"`. A report
   is usually written right after the event, so this fallback is flagged,
   not hidden.

`precision` says how exact the result is: `minute`, `hour`,
`part_of_day`, `day` or `unknown`.

### Coordinates

Reports come from **Israel, Judea and Samaria, Gaza, Lebanon, Syria,
Jordan and Egypt**. Coordinates are found two ways, and code checks and
converts both:

1. **The model reads any notation** (the prompt's "coordinates" section).
   For each coordinate it returns its parts, not a result: the exact text
   (`raw`), the system (`utm` / `itm` / `grid` / `geo`), the zone if one is
   written, and which digits are the easting and the northing (or the
   latitude and the longitude). `app/bl/model_coordinates.py` then:
   - keeps it only if `raw` is in the report and every digit the model
     used is in `raw`. The model may split a notation, never complete,
     convert or invent digits; a "helpfully" completed `3594828` for a
     written `594828` is dropped;
   - converts it itself (pyproj; degrees/minutes/seconds by arithmetic);
   - tries the model's reading first, then the other order and the other
     grids, so a wrong `system` or zone from the model is corrected rather
     than trusted.
2. **A regex scan** (`app/bl/coordinates/scan.py`) finds the usual shapes on
   every report whether or not the model did, so a coordinate the model
   misses is not lost.

| Written | Read as | Example → place |
|---|---|---|
| `714103/594828` (6 / 6) | Shortened UTM zone 36: the northing's leading `3` dropped. The reports' usual form | Jenin |
| `702818/3500548` (6 / 7) | Full UTM, zone 36 (37 and 35 only if 36 lands outside every area) | Hebron |
| `219000/626000`, `X=219000 Y=626000`, `ITM 219000/626000` | ITM (EPSG:2039) | Jerusalem |
| `N36 714103 3594828`, `n36 0714103 3594828`, `36N 714103E 3594828N`, `UTM 36N: 714103/3594828` | UTM in the written zone | Jenin |
| `37N 230000 3660000` | UTM zone 37 | southern Syria |
| `32.4701, 35.2781`, `N32.4701 E35.2781`, `35.2781E 32.4701N` | WGS84 decimal degrees; letters decide which is which | Jenin |
| `32°28'12.3"N 35°16'41.4"E`, `32°28.205'N 35°16.690'E`, `צפון 32.47 מזרח 35.28` | WGS84 degrees-minutes(-seconds) | Jenin |

Separators between two grid numbers: `/ \ , ; : | _ - – —`, or spaces only
(after `נ"צ`, a zone, `UTM`/`ITM`/`geo`). `234500-444444` and
`123456;123455` are read like `714103/594828`.

**Which reading wins** (`app/bl/coordinates/choice.py`). Each reading is
placed in an *area*: `core` (Israel, Judea and Samaria, Gaza) or
`extended` (Lebanon, Syria, Jordan, Egypt), one box per country, so a
swapped pair landing at sea is not "in". With the wider area the grids'
ranges overlap: `219000/626000` is Jerusalem as ITM *and* Sinai as
shortened UTM. The order is:

1. what the report states (a written zone, a named grid), if it lands in any area;
2. a reading in the core;
3. the written order before the swapped one;
4. UTM before ITM.

When another reading also lands in an area, the coordinate carries a
warning naming it.

Several coordinates in one report → `MULTIPOINT`. A report naming a place
without coordinates (`סמוך לחוות גלעד`) gets `geo = NULL` and the place in
`location_text`, ready for a gazetteer later.

### The model client

`app/dal/llm/` is PakashAgent's client, trimmed:

- **Degradation ladder.** It tries `json_schema` → `json_object` → plain →
  plain with the system prompt merged into the user turn. It steps down
  only on a 400 and remembers the rung that worked, so a server that
  refuses `json_schema` costs that round-trip once.
- **Parse retry.** If the reply is not valid JSON, the reply and a
  correction are sent back once. Two failures raise a Hebrew error.
- **Transient retry.** Connection errors, 429 and 5xx are retried up to 3
  times with jittered backoff and `Retry-After` honoured. A read timeout
  is not retried.
- **Context overflow.** A prompt over the context window raises a clear
  error instead of walking the ladder.
- **Logging.** Only counts and timings are logged, never the prompt or the
  reply.

---

## The database

The service expects the table as it exists in `spear`:

| Column | Type | Used for |
|---|---|---|
| `content` | text | Read: the report |
| `reporter` | text | Read, returned |
| `insert_time` | timestamp | Read: the anchor; batch order and filters |
| `geo` | geometry(Geometry,4326) | **Written** |
| `event_time` | timestamp | **Written** |
| `origin_group` | text | Read, returned |
| `Essence`, `Sub-essence` | text | Not touched |

On startup (`RHX_AUTO_MIGRATE=true`) it adds, idempotently and under an
advisory lock so several replicas can start together:

| Column | Type | Why |
|---|---|---|
| `id` | `bigserial` + unique index | The table had no key to write back by. Existing rows are numbered when it is added |
| `extracted_at` | `timestamptz` | Marks a row processed, so a report with nothing to find is not re-sent on every batch |
| `extraction` | `jsonb` | The full result, queryable |

and a partial index on `insert_time WHERE extracted_at IS NULL`.

If the database user may not `ALTER TABLE`, run these once as an owner and
set `RHX_AUTO_MIGRATE=false`:

```sql
ALTER TABLE regional_history.temp_data_store ADD COLUMN IF NOT EXISTS id BIGSERIAL;
CREATE UNIQUE INDEX IF NOT EXISTS temp_data_store_rhx_id_idx ON regional_history.temp_data_store (id);
ALTER TABLE regional_history.temp_data_store ADD COLUMN IF NOT EXISTS extracted_at timestamptz;
ALTER TABLE regional_history.temp_data_store ADD COLUMN IF NOT EXISTS extraction jsonb;
CREATE INDEX IF NOT EXISTS temp_data_store_rhx_pending_idx
    ON regional_history.temp_data_store (insert_time) WHERE extracted_at IS NULL;
```

Write-back rules:

- `event_time` and `geo` are filled **only where NULL**, unless `overwrite`.
- No coordinates **never clears** an existing `geo`, even with `overwrite`.
- `extraction` and `extracted_at` are always written.
- A row whose model call failed is **not written at all**, so it stays
  pending and the next batch retries it.

---

## Development

```bash
pip install -e '.[dev]'
python -m pytest -q                       # unit + API tests, no services needed
```

The database tests run against a real PostgreSQL with PostGIS. They create
and drop their own schema, `rhx_test_regional_history`:

```bash
RHX_TEST_DATABASE_URL=postgresql://postgres@localhost:5432/postgres python -m pytest -q tests/test_postgres.py
```

After changing `TIME_WORDS` or a coordinate hint, measure the rules on a
WhatsApp export (local file, never committed; no model, no database):

```bash
python -m app.measure_rules path/to/export.txt
```

It prints the share settled by rules, the escalation reasons, and a sample
of reports settled with `insert_time` to read for missed time words.

After changing a route or a contract, regenerate the committed schema (a
test fails until you do):

```bash
python -m app.export_openapi
```

Layout:

```
app/
  main.py                 FastAPI routes + composition root (Container)
  contracts.py            request/response models (what /docs shows)
  config.py               Settings (RHX_ env, .env)
  errors.py               Hebrew errors with HTTP status
  export_openapi.py       writes docs/openapi.json
  measure_rules.py        how much the rules settle, on a WhatsApp export
  bl/                     decisions, no SQL, no HTTP
    extractor.py          one report → result: rules, then the model if needed (mode)
    rules/                the cheap path: time rules, coordinate hints, escalation. No model
    clock.py              explicit clocks, shared by the rules and the model path
    model_schema.py       the JSON shape the model is asked for; loads the prompt
    coordinates/          areas, grids (pyproj), choice, regex scan. No model
    model_coordinates.py  the model's coordinate parts, checked and converted
    coordinate_selection.py  scan + model's coordinates together, with trace steps
    time_resolver.py      checks the model's time, fallbacks
    report_service.py     one row / a batch, with write-back
    prompts/extract.md    the prompt
  dal/                    fetches and sends, no decisions
    database.py           psycopg pool
    reports_repository.py the only SQL; migrate()
    llm/                  the OpenAI-compatible JSON client
tests/                    pytest; fakes.py holds the fake model
ui/                       the web page (Next.js, TypeScript); see ui/CLAUDE.md
docs/
  API.md                  the API reference
  DECISIONS.md            why things are the way they are
  openapi.json            generated schema
```

Each directory has a `CLAUDE.md` with its rules.

---

## Operations

- **Draining the table:** call `/batch` repeatedly; stop when `succeeded`
  is `0` (failing rows are selected again every time). There is a loop in
  [`docs/API.md`](docs/API.md#post-batch).
- **Throughput:** most reports need no model call (`by_rules` in the batch
  response); the rest make one each, `RHX_LLM_MAX_CONCURRENCY` at a time.
  Keep `RHX_DATABASE_POOL_SIZE` above it.
- **Cheap backfill:** run `/batch` with `"mode": "rules"` first, so
  everything the rules settle is written at once without the model, then
  with `"mode": "auto"` for what is left (`deferred`).
- **After changing the prompt or model:** re-run with
  `{"reprocess": true, "overwrite": true}`, ideally on a date range first,
  with `dry_run`.
- **Logs:** `rhx.llm` writes one line per model call (model, ladder rung,
  tokens, retries, seconds); `rhx.reports` writes one line per failed row.
  Report text is never logged.
- **Quality checks:** the SQL in [`docs/API.md`](docs/API.md#what-is-written-back)
  finds rows whose time is only `insert_time`, rows with warnings, places
  without coordinates, and how many rows each path settled.

---

## Limitations

- **No geocoding.** Place names are returned as text; `geo` is set only
  from coordinates written in the report.
- **No place name on the rules path.** `location_text` is filled only when
  the model is called.
- **A time word the rules do not know is a silent miss**: the report gets
  `insert_time` without escalating. The vocabulary (`TIME_WORDS`) was
  checked against the sample; add a word there, with a test, when one
  turns up.
- **One event time per report.** A report covering several events gets the
  first event's time.
- **MGRS** (`36R YA 12345 67890`) is not converted.
- **Areas are boxes, not borders.** A box over-covers (Egypt's takes in
  part of the Red Sea), so "in an area" means plausible, not verified.
  Readings outside every box are discarded. The boxes are in
  `app/bl/coordinates/areas.py`.
- **A bare grid pair can be genuinely ambiguous** in the wider area; the
  core wins and a warning names the alternative.
- **No authentication** on the API. Run it on a closed network.
- `/batch` is synchronous; for very large backlogs, call it in a loop.

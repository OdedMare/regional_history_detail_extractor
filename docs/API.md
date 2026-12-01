# API reference

Base URL: wherever `uvicorn app.main:app` listens (e.g. `http://localhost:8000`).
All bodies are JSON (`Content-Type: application/json`), UTF-8, Hebrew left as-is.

The running service also serves:

- `/docs`: Swagger UI, where you can try every route
- `/redoc`: ReDoc
- `/openapi.json`: the schema, also committed as [`openapi.json`](openapi.json)

| Method | Path | Touches the table | Calls the model |
|---|---|---|---|
| `GET` | [`/health`](#get-health) | reads (`SELECT 1`) | no |
| `POST` | [`/extract`](#post-extract) | no | only when needed ([`mode`](#modes-rules-first-the-model-when-needed)) |
| `POST` | [`/reports/{id}/extract`](#post-reportsidextract) | reads one row, writes it back | only when needed |
| `POST` | [`/batch`](#post-batch) | reads N rows, writes them back | only for the rows that need it |

There is no authentication. Run the service on a closed network or behind a proxy that adds it.

---

## Conventions

**Times.** Every time in a request or response is a local wall-clock time
in `RHX_TIMEZONE` (default `Asia/Jerusalem`), ISO 8601, without an offset:
`2025-01-23T20:30`. That matches the table, whose `insert_time` and
`event_time` are `timestamp` (no time zone). A request time *with* an
offset (`2025-01-23T18:30:00Z`) is converted to local time first.

**Coordinates.** Output is always WGS84 (EPSG:4326). `geo_wkt` is in
**lon lat** order, as WKT and PostGIS expect: `POINT(35.2781560 32.4700770)`.
The `lat`/`lon` fields are named explicitly.

**Errors.** Every error is `{"detail": "<Hebrew message>"}`:

| Status | When |
|---|---|
| `404` | `/reports/{id}/extract`: no row with that id |
| `422` | The body failed validation (FastAPI's standard shape: `detail` is a list) |
| `502` | The model was unreachable, timed out, or returned invalid JSON twice |
| `500` | Anything else (for example, the database is down during a request) |

`/batch` does **not** fail as a whole when single rows fail. Each failed
row is listed with its error, and the response is still `200`.

**Warnings.** Every result carries `warnings`: plain English strings naming
what the service rejected or doubted, such as a model time outside the
window or a coordinate that is not in the text. Warnings are not errors:
the result is still valid and was still saved.

---

## Modes: rules first, the model when needed

Every extraction route takes `mode`:

| `mode` | What runs | Writes a report that needs the model? |
|---|---|---|
| `auto` (default) | Rules first (no model). The model only if the rules find something they cannot settle | yes, with the model's result |
| `rules` | Rules only; the model is never called | **no**: it comes back with `needs_model: true`, stays pending (`extracted_at` NULL), and no fallback time enters the table |
| `model` | The model always | yes |

The rules settle a report with no time words (→ `insert_time`) or exactly
one clock (→ that clock), and the coordinates the regex scan reads. Any of
these sends it to the model, each recorded in
[`escalated_because`](#the-extraction-object):

| `code` | When | Example `evidence` |
|---|---|---|
| `relative_time` | a relative or part-of-day expression, a date, a weekday, a clock in words | `אמש`, `לפני כשעה`, `בשעות ה`, `23.01`, `ביום שני` |
| `several_clocks` | more than one distinct clock | `בשעה 20:30, בשעה 21:15` |
| `coordinate_hint` | coordinate-like text the scan did not read (6–7 digits, `°`, a standalone `נ"צ`, `N36`, `UTM`, decimal degrees) | `33°16'48"N` |
| `ambiguous_coordinate` | a coordinate the scan read, with another reading in an area | `219000/626000` |
| `forced` | `mode: "model"` | `mode=model` |

On the rules path `location_text` and `reasoning` are null. On a sample of
4,370 real reports, 97.5% were settled by rules.

---

## `GET /health`

Reports whether Postgres is reachable and which model is configured. Always
returns `200`. It does not call the model, so a healthy response does not
prove the model server is up. `POST /extract` does.

```bash
curl -s localhost:8000/health
```

```json
{"database": true, "model": "gemma3:27b", "model_url": "http://localhost:11434/v1"}
```

| Field | Type | Meaning |
|---|---|---|
| `database` | bool | `SELECT 1` succeeded |
| `model` | string | `RHX_LLM_MODEL` |
| `model_url` | string | `RHX_LLM_BASE_URL`, with any pasted `/chat/completions` removed |

---

## `POST /extract`

Extracts from any text. It reads nothing from and writes nothing to the
table, so use it to try a report, a model, or a prompt change.

### Request

| Field | Type | Required | Meaning |
|---|---|---|---|
| `content` | string | yes | The report text |
| `insert_time` | datetime | no | The anchor for relative times. Default: now, in `RHX_TIMEZONE` |
| `trace` | bool | no | Also return [`trace`](#trace-post-extract-only): how every value was reached. The UI sends `true` |
| `mode` | `"auto"` \| `"rules"` \| `"model"` | no | [How to extract](#modes-rules-first-the-model-when-needed). Default `auto` |

```bash
curl -s localhost:8000/extract -H 'content-type: application/json' -d '{
  "content": "*שומרון-* ז.א בשעה 20:30 סמוך ליצהר, נ.צ 714103/594828, א.נ.א.נ.",
  "insert_time": "2025-01-23T21:00"
}'
```

### Response `200`: an [extraction](#the-extraction-object)

```json
{
  "content": "*שומרון-* ז.א בשעה 20:30 סמוך ליצהר, נ.צ 714103/594828, א.נ.א.נ.",
  "insert_time": "2025-01-23T21:00",
  "event_time": "2025-01-23T20:30",
  "time": {
    "value": "2025-01-23T20:30",
    "source": "text",
    "expression": "בשעה 20:30",
    "precision": "minute",
    "warnings": []
  },
  "location": {
    "coordinates": [
      {"raw": "714103/594828", "grid": "UTM36N_SHORT",
       "lat": 32.470077, "lon": 35.278156,
       "easting": 714103, "northing": 3594828, "warnings": []}
    ],
    "geo_wkt": "POINT(35.2781560 32.4700770)",
    "location_text": "סמוך ליצהר"
  },
  "reasoning": "כתוב 'בשעה 20:30' והדיווח נקלט ב-21:00 באותו יום, לכן 20:30 היום. יש נ\"צ אחד. המקום: סמוך ליצהר.",
  "warnings": []
}
```

With `"trace": true` the response also has a [`trace`](#trace-post-extract-only) object.

---

## `POST /reports/{id}/extract`

Extracts one row of `temp_data_store`, identified by the `id` column the
service adds on startup, and writes the result back. The row is processed
even if it was processed before. The body is optional.

### Request

| Field | Type | Default | Meaning |
|---|---|---|---|
| `dry_run` | bool | `false` | Extract and return; write nothing |
| `overwrite` | bool | `false` | Replace an existing `event_time` / `geo` (see [write-back](#what-is-written-back)) |
| `mode` | `"auto"` \| `"rules"` \| `"model"` | `auto` | [How to extract](#modes-rules-first-the-model-when-needed) |

```bash
curl -s -X POST localhost:8000/reports/1/extract                      # extract and save
curl -s localhost:8000/reports/1/extract -H 'content-type: application/json' \
     -d '{"dry_run": true}'                                         # look only
```

### Response `200`

An [extraction](#the-extraction-object) plus the row's identity and the outcome:

| Field | Type | Meaning |
|---|---|---|
| `id` | int | The row |
| `reporter` | string \| null | From the row |
| `origin_group` | string \| null | From the row |
| `insert_time` | string \| null | From the row; the anchor that was used |
| `saved` | bool | Whether the row was written (`false` on `dry_run`, and when `needs_model`) |

`404` means no row has that id. `502` means the model was needed and
failed, and the row was not written.

---

## `POST /batch`

Processes the next rows that need it, oldest `insert_time` first, and
writes each one back as it finishes.

**Which rows:** `content` is not empty, **and** `extracted_at IS NULL`
(unless `reprocess`), **and** `insert_time` falls inside `[since, until)`
when those are given. Rows with a NULL `insert_time` come last.

**How:** `RHX_LLM_MAX_CONCURRENCY` rows run in parallel. Under `auto`
most rows are settled by rules in milliseconds; the rest make one model
call each. A row whose model call fails is returned with its error and
**not written**, so its `extracted_at` stays NULL and the next batch tries
it again; rows the rules settle are still written while the model is down.
Under `rules`, a row that needs the model is returned with
`needs_model: true` and not written (`deferred`). The call is synchronous:
it returns when every selected row is done. Size `limit` to your HTTP
client's timeout: at roughly 5–20 s per model row on a local model, only
the model rows count.

### Request (body optional)

| Field | Type | Default | Meaning |
|---|---|---|---|
| `limit` | int 1–1000 | `50` | Most rows to process |
| `since` | datetime | — | Only `insert_time >= since` |
| `until` | datetime | — | Only `insert_time < until` |
| `reprocess` | bool | `false` | Include rows already processed |
| `dry_run` | bool | `false` | Extract and return; write nothing (and so do not mark rows processed) |
| `overwrite` | bool | `false` | As in `/reports/{id}/extract` |
| `mode` | `"auto"` \| `"rules"` \| `"model"` | `auto` | [How to extract](#modes-rules-first-the-model-when-needed) |

```bash
# Cheapest backfill: everything the rules settle, no model at all ...
curl -s localhost:8000/batch -H 'content-type: application/json' -d '{"limit": 1000, "mode": "rules"}'
# ... then the rest (the deferred rows) with the model
curl -s localhost:8000/batch -H 'content-type: application/json' -d '{"limit": 100}'

# A first look: 20 rows, nothing written
curl -s localhost:8000/batch -H 'content-type: application/json' -d '{"limit": 20, "dry_run": true}'

# Process one day
curl -s localhost:8000/batch -H 'content-type: application/json' \
     -d '{"limit": 500, "since": "2025-01-23T00:00", "until": "2025-01-24T00:00"}'

# Re-run everything after a prompt change, replacing earlier values
curl -s localhost:8000/batch -H 'content-type: application/json' \
     -d '{"limit": 1000, "reprocess": true, "overwrite": true}'
```

To drain the whole table, call `/batch` repeatedly until `selected` is `0`.
Since a failing row is selected again on every call, stop when `succeeded`
is `0`, not only when `selected` is `0`:

```bash
while :; do
  r=$(curl -s localhost:8000/batch -H 'content-type: application/json' -d '{"limit": 100}')
  echo "$r" | python -c 'import json,sys; d=json.load(sys.stdin); print(d["selected"], d["succeeded"], d["failed"])'
  [ "$(echo "$r" | python -c 'import json,sys; print(json.load(sys.stdin)["succeeded"])')" = 0 ] && break
done
```

### Response `200`

| Field | Type | Meaning |
|---|---|---|
| `selected` | int | Rows picked |
| `succeeded` | int | Rows extracted (and saved, unless `dry_run`) |
| `failed` | int | Rows that failed; not written |
| `deferred` | int | `mode: "rules"`: rows that need the model; not written, still pending |
| `by_rules` | int | Rows settled without the model |
| `by_model` | int | Rows the model was called for |
| `dry_run` | bool | Echo of the request |
| `results` | array | One entry per row, in `insert_time` order: a [report result](#response-200-1) or a failure |

A failure entry:

```json
{"id": 17, "error": "המודל לא ענה בתוך מגבלת הזמן (RHX_LLM_TIMEOUT_SECONDS)."}
```

---

## The extraction object

| Field | Type | Meaning |
|---|---|---|
| `content` | string | The text that was read |
| `insert_time` | string \| null | The anchor that was used |
| `event_time` | string \| null | The event time: `time.value`, repeated at the top level for convenience |
| `time` | object | [Below](#time) |
| `location` | object | [Below](#location) |
| `reasoning` | string \| null | The model's own 2–4 sentence explanation, in Hebrew, of how it read the time and the place. Written first in its reply, so it reasons before it answers. Stored with the rest. Null on the rules path |
| `method` | `"rules"` \| `"model"` | Which path produced the result |
| `escalated_because` | array | Why the model was (or, under `mode: "rules"`, would have been) called: `{"code", "evidence"}`, codes [above](#modes-rules-first-the-model-when-needed). Empty when the rules were enough |
| `needs_model` | bool | `mode: "rules"` only: the report needs the model, so it is not written. `event_time` is then only the rules' provisional value |
| `warnings` | string[] | Everything rejected or doubted, including the warnings of `time` and of each coordinate |

### `time`

| Field | Type | Meaning |
|---|---|---|
| `value` | string \| null | Local ISO time, minute precision. Date-only readings are midnight with `precision: "day"` |
| `source` | enum | Where `value` came from (below) |
| `expression` | string \| null | The words in the report that were read, e.g. `"בשעות הבוקר"` |
| `precision` | enum | `minute` (an exact clock), `hour` ("לפני כשעה"), `part_of_day` (morning/evening/night), `day`, `unknown` |
| `warnings` | string[] | e.g. `model time 2024-03-01T10:00 is outside the window around insert_time; ignored` |

| `source` | Meaning |
|---|---|
| `text` | The model's reading of the report, accepted after the checks below |
| `text_clock` | An explicit `בשעה HH:MM` / `HH:MM` in the text (read by the rules, or because the model returned nothing usable), on the anchor's day (the day before if that would be over an hour after the anchor). On the rules path, a stated date with that one clock (`תאריך זיהוי - 21/9/23` + `שעה - 15:30`, R19) gives that date instead |
| `insert_time` | No usable time in the report; `value` is `insert_time` itself |
| `none` | No usable time and no `insert_time` |

A model time is accepted only if it parses as ISO 8601 and lies between
`insert_time − RHX_MAX_LOOKBACK_DAYS` (14) and `insert_time + RHX_MAX_LOOKAHEAD_HOURS` (24).

How the model is told to read times (`app/bl/prompts/extract.md`):

| In the report | Read as |
|---|---|
| `בשעה 20:30`, `בשעה 2030`, `שמונה וחצי בערב` | that clock time, anchor's day (the day before if later than the anchor) |
| `23.01`, `23/1`, `23.1.25` | day.month, the anchor's year |
| `לפני כשעה`, `לפני 4 שעות`, `לפני יומיים` | anchor minus that |
| `היום`, `אתמול`, `שלשום` | that day |
| `אמש` | the previous evening, ~21:00 |
| `הלילה` | the night just past (~02:00) if the anchor is morning, else ~23:00 |
| `ביום שני` | the most recent Monday not after the anchor |
| `בשעות הבוקר` / `בצהריים` / `אחה"צ` / `בערב` / `בלילה` / `לפנות בוקר` | 08:00 / 12:00 / 15:00 / 19:00 / 23:00 / 05:00 |
| nothing, `כעת`, `ברגעים אלו` | null → `source: "insert_time"` |

### `location`

| Field | Type | Meaning |
|---|---|---|
| `coordinates` | array | Every coordinate in the report, in written order, deduplicated |
| `geo_wkt` | string \| null | `POINT(lon lat)` for one, `MULTIPOINT((lon lat), …)` for several, null for none. This is what is written to `geo` |
| `location_text` | string \| null | The place in the report's own words: `"ציר 'אצבע' סמוך לחוות גלעד"`, `"מעבר ריחן"`. Only the brigade tag (`שומרון`) when nothing more specific is written |

Each coordinate:

| Field | Type | Meaning |
|---|---|---|
| `raw` | string | As written, e.g. `"714103/594828"`, `"N36 714103 3594828"` |
| `grid` | string | `UTM<zone>N` (e.g. `UTM36N`, `UTM37N`), `UTM<zone>N_SHORT` (6-digit northing, leading `3` dropped), `ITM`, `WGS84` |
| `lat`, `lon` | float | WGS84, 6 decimals |
| `easting`, `northing` | int \| null | The grid values; a shortened northing is completed (`594828` → `3594828`). Null for `WGS84` |
| `area` | `"core"` \| `"extended"` | `core`: Israel, Judea and Samaria, Gaza. `extended`: Lebanon, Syria, Jordan, Egypt (country boxes, not borders) |
| `warnings` | string[] | e.g. `ambiguous: also readable as UTM36N_SHORT at 29.0932, 34.2947 (neighbouring country); ITM was chosen` |

What the service reads:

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

**Two sources, one set of checks.** The model reads any notation and
returns each coordinate's parts (below); a regex scan finds the usual
shapes regardless. A model coordinate is kept only if its `raw` text is in
the report and every digit it used is in `raw`. Code does every
conversion, and tries the model's reading first, then the other order and
the other grids.

**Which reading wins:** what the report states (a written zone, a named
grid), if it lands in any area; else a reading in the core; else the
written order; else UTM before ITM. Another reading that also lands in an
area is named in a warning.

The model's reply for one coordinate (in `trace.model.reply.coordinates`):

```json
{"raw": "N36 714103 3594828", "system": "utm", "zone": 36,
 "easting": "714103", "northing": "3594828", "lat": null, "lon": null}
```

`system`: `grid` (two numbers, no system named: the usual case), `utm` (a
zone or "UTM" is written), `itm` (ITM is named), `geo` (degrees; `lat`
and `lon` as written, e.g. `"32°28'12.3\"N"`).

### `trace` (`POST /extract` only)

How the result was reached. It is returned only when asked for and never
stored. The UI renders it as "תהליך המחשבה". The step texts are Hebrew
and meant for people; do not parse them.

| Field | Type | Meaning |
|---|---|---|
| `anchor` | string | The `insert_time` line, with the weekday (what the model is given, if called) |
| `decision` | string[] | Rules or model, and why: one `✗` line per reason with its words, then the conclusion (`←`); or `✓` and "the rules were enough" |
| `system_prompt`, `user_turn` | string \| null | Exactly what was sent to the model; null when it was not called |
| `model` | object \| null | The model call (below); null when it was not called |
| `model.model` | string | The model id |
| `model.rung` | string | The output mode the server accepted: `json_schema`, `json_object`, `plain`, `merged` |
| `model.attempts` | int | `2` when the first reply was not valid JSON |
| `model.seconds`, `model.prompt_tokens`, `model.completion_tokens` | number | The call's cost |
| `model.reasoning_content` | string \| null | The model's internal thinking, when the server returns it (reasoning models: vLLM `reasoning_content`, Ollama `reasoning`) |
| `model.reply` | object | The model's JSON reply, **before** any check |
| `time_steps` | string[] | The time decision in order. A step starting `✓` passed a check, `✗` was rejected, `←` is the conclusion |
| `coordinate_steps` | array | One per coordinate looked at (below) |

Each coordinate step:

| Field | Type | Meaning |
|---|---|---|
| `source` | `"text"` \| `"model"` | Found by scanning the text, or returned by the model |
| `raw` | string | As written / as returned |
| `kept` | bool | Whether it is in the result |
| `note` | string | Why, in Hebrew: the grid it was read as; "already found by the scan"; "the digits are not in the report, the model invented them" |
| `readings` | array | Every reading tried, in both orders: `order` (`as_written`/`swapped`), `grid`, `lat`, `lon`, `easting`, `northing`, `area` (`core`/`extended`/null), `in_region`, `chosen` (the one that became the coordinate). Empty for a model step that only confirms a coordinate the scan already found |

---

## What is written back

For `/reports/{id}/extract` and `/batch` without `dry_run`, one `UPDATE` per row:

| Column | Written |
|---|---|
| `event_time` | `time.value`, if the column is NULL or `overwrite`, and the value is not null |
| `geo` | `ST_GeomFromText(geo_wkt, 4326)`, if the column is NULL or `overwrite`, and there are coordinates. **No coordinates never clears an existing `geo`**, even with `overwrite` |
| `extraction` | The full response object (`jsonb`), always |
| `extracted_at` | `now()`, always. This marks the row processed |

Columns the service adds on startup (`RHX_AUTO_MIGRATE=true`; idempotent,
under an advisory lock):

| Column | Type | Why |
|---|---|---|
| `id` | `bigserial`, unique index | The table had no key; existing rows are numbered when it is added |
| `extracted_at` | `timestamptz` | So a report with nothing to find is not sent to the model on every batch |
| `extraction` | `jsonb` | The whole result, queryable: `SELECT extraction->'location'->>'location_text' …` |

Plus a partial index on `insert_time WHERE extracted_at IS NULL`, which `/batch` uses.

Useful queries:

```sql
-- what is left
SELECT count(*) FROM regional_history.temp_data_store WHERE extracted_at IS NULL;

-- reports where the time is only the insert time
SELECT id, content FROM regional_history.temp_data_store
WHERE extraction->'time'->>'source' = 'insert_time';

-- anything the service doubted
SELECT id, extraction->'warnings' FROM regional_history.temp_data_store
WHERE jsonb_array_length(extraction->'warnings') > 0;

-- how many rows each path settled
SELECT extraction->>'method' AS method, count(*) FROM regional_history.temp_data_store
WHERE extracted_at IS NOT NULL GROUP BY 1;

-- why the model was called
SELECT reason->>'code' AS code, count(*) FROM regional_history.temp_data_store,
       jsonb_array_elements(extraction->'escalated_because') AS reason
GROUP BY 1 ORDER BY 2 DESC;

-- a place name but no coordinates: candidates for geocoding later
SELECT id, extraction->'location'->>'location_text' FROM regional_history.temp_data_store
WHERE geo IS NULL AND extraction->'location'->>'location_text' IS NOT NULL;
```

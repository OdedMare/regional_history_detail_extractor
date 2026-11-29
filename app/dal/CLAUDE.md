# Data access (`app/dal/`)

Fetches and sends. Makes no decisions.

| File | Owns |
|---|---|
| `database.py` | `Database`: the psycopg 3 pool, opened lazily; `search_path` set once per connection in `configure` |
| `reports_repository.py` | **All SQL**: `migrate`, `ping`, `get`, `pending`, `save` |
| `llm/` | The OpenAI-compatible JSON client. See [llm/CLAUDE.md](llm/CLAUDE.md) |

## The table

`regional_history.temp_data_store` is not ours: other systems read and
write it. Its own columns are `content, reporter, insert_time, geo
geometry(Geometry,4326), event_time, origin_group, "Essence", "Sub-essence"`.

`migrate()` adds, with `IF NOT EXISTS` under advisory lock `0x52485844`:
`id BIGSERIAL` + unique index, `extracted_at timestamptz`, `extraction
jsonb`, and a partial index on `insert_time WHERE extracted_at IS NULL`.
Each statement commits on its own, so one failure does not undo the rest.

## Rules

- **Identifiers through `psycopg.sql.Identifier`**, values through
  parameters. Schema and table names come from settings.
- **`"Essence"` and `"Sub-essence"` are never touched.** If they are ever
  read, they need quoting (capitals, a hyphen).
- **`save` fills only NULL columns unless `overwrite`, and never writes a
  NULL `geo` or `event_time`** (the `CASE … AND value IS NOT NULL` guards).
- **Every new column or index goes in `migrate()`** as an idempotent
  statement, documented in README's "The database", with the manual SQL.
- **Explicit host/port/user/password/name override the URL** (`credentials`);
  only non-empty parts are passed.
- **The pool opens lazily** so the service starts while Postgres is down;
  `/health` reports it. `Database.close()` runs on shutdown.
- Never log row contents.

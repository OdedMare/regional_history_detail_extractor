# Tests

```bash
python -m pytest -q
RHX_TEST_DATABASE_URL=postgresql://postgres@localhost:5432/postgres python -m pytest -q tests/test_postgres.py
```

| File | Covers | Needs |
|---|---|---|
| `test_coordinates.py` | The regex scan: separators, written zones, areas, ambiguity warnings, non-coordinates, WKT | — |
| `test_model_coordinates.py` | The model's coordinate parts: every notation, invented and completed digits dropped, a wrong system or zone corrected | — |
| `test_time_resolver.py` | Window check, offsets, clock fallback, insert_time fallback | — |
| `test_measure_rules.py` | Reading Android and iOS WhatsApp exports | — |
| `test_rules.py` | The rules path: no time words, one clock, a stated date with one clock (R19), every escalation (relative time, several clocks, coordinate hints, ambiguity), and the false positives that must not escalate (`תמנ"צ`, `נציג`, unit numbers) | — |
| `test_extractor.py` | Model reply + checks: invented coordinates dropped, missed ones found | — |
| `test_llm_client.py` | Ladder step-down and memory, parse retry, overflow, URL normalising | — |
| `test_api.py` | Routes, status codes, dry_run, batch failures, `docs/openapi.json` freshness | — |
| `ui/tests/*.test.mjs` | The UI's pure logic: WhatsApp line parsing, highlighting, labels (`cd ui && npm test`, Node 22+ strips the types) | Node 22+ |
| `test_postgres.py` | `migrate` (idempotent, numbers rows), `pending`, `save` rules, SRID | PostgreSQL + PostGIS; skipped without `RHX_TEST_DATABASE_URL` |

## Rules

- **Model-path tests say `mode="model"`.** The default `auto` settles a
  simple report by rules and never calls the fake model, so a test about
  checking the model's reply must force it.
- **No test calls a real model.** Use `fakes.FakeLLM` (a fixed reply or an
  error) or the fake OpenAI client in `test_llm_client.py`.
- **`test_postgres.py` owns its schema** (`rhx_test_regional_history`) and
  drops it; never point it at the real `regional_history` schema.
- **Coordinates are asserted by place**, against known points: 714103/594828
  is Jenin (32.470, 35.278), 702818/3500548 is Hebron (31.622, 35.138).
- **A bug found in a real report becomes a test** with that report's text
  (or the smallest part of it that reproduces it).
- Settings in tests: `Settings(_env_file=None, …)`, so a developer's `.env`
  cannot change a result.

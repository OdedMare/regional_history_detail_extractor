# LLM client (`app/dal/llm/`)

Ported from PakashAgent's `backend/app/dal/llm/` and trimmed to one role and
no slots. Works against Ollama, vLLM, OpenAI and other OpenAI-compatible
servers.

| File | Owns |
|---|---|
| `client.py` | `OpenAIJsonClient.complete_json(system, user, schema)`: the only entry point; client construction; the parse retry; the log line |
| `ladder.py` | The rungs (`attempts`), walking them (`complete`), reasoning-effort fields, context-overflow detection |
| `retry.py` | Transient-error retry: 3 attempts, jittered geometric backoff capped at 8 s, `Retry-After` honoured |
| `json_parser.py` | `extract_json`: strips fences, takes the outermost braces |

## Behaviour

- **Ladder:** `json_schema` → `json_object` → plain → plain with the system
  prompt merged into the user turn. Only `BadRequestError` steps down. The
  rung that answered is remembered per (model, schema) for the process.
- **Context overflow** (400 text matching `_CONTEXT_OVERFLOW_MARKERS`) raises
  at once: no rung can shorten a prompt.
- **Parse retry:** an invalid or empty reply is sent back with a correction,
  once. Two failures raise `ModelError`.
- **Timeouts:** `RHX_LLM_TIMEOUT_SECONDS` bounds a read (0 = none); connect
  is always 30 s. A read timeout is not retried. SDK retries are off
  (`max_retries=0`).
- **TLS is not verified** (`httpx.Client(verify=False)`), as in PakashAgent.
- **No key needed** for local servers: a placeholder is sent.

## Rules

- Errors leaving this package are `ModelError` with Hebrew text.
- Adding a rung means adding it to `ladder.attempts`, nowhere else.
- Never log the prompt, the reply, or the key. One line per call: model,
  rung, tokens, retries, seconds.
- Never fail over to another model.
- Keep it in step with PakashAgent's client when that one gains a fix for a
  server quirk: same names, same shape.

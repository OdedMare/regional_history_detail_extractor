"""The OpenAI-compatible JSON client, ported from PakashAgent's `dal/llm/`.

| Module | Owns |
|---|---|
| `client.py` | `OpenAIJsonClient.complete_json` -- the one method callers use |
| `ladder.py` | The degradation ladder: schema -> JSON mode -> plain -> merged |
| `retry.py` | Transient-failure retry with jittered backoff |
| `json_parser.py` | `extract_json` -- strips fences, finds the object |
"""

from app.dal.llm.client import OpenAIJsonClient

__all__ = ["OpenAIJsonClient"]

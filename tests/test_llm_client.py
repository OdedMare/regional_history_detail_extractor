from types import SimpleNamespace

import httpx
import pytest
from openai import BadRequestError

from app.config import Settings
from app.dal.llm import OpenAIJsonClient
from app.errors import ModelError


def _response(content):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )


def _bad_request(message="response_format json_schema not supported"):
    request = httpx.Request("POST", "http://model/v1/chat/completions")
    return BadRequestError(message, response=httpx.Response(400, request=request), body=None)


class FakeCompletions:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, model, **kwargs):
        self.calls.append(kwargs)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return _response(step)


def _client(script):
    client = OpenAIJsonClient(Settings(_env_file=None))
    completions = FakeCompletions(script)
    client._client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return client, completions


def test_steps_down_and_remembers_the_rung():
    client, completions = _client([_bad_request(), '```json\n{"a": 1}\n```', '{"a": 2}'])
    assert client.complete_json("s", "u", {"type": "object"}) == {"a": 1}
    assert completions.calls[0]["response_format"]["type"] == "json_schema"
    assert completions.calls[1]["response_format"]["type"] == "json_object"
    assert client.complete_json("s", "u", {"type": "object"}) == {"a": 2}
    assert completions.calls[2]["response_format"]["type"] == "json_object"


def test_retries_once_on_bad_json():
    client, completions = _client(["not json", '{"ok": true}'])
    assert client.complete_json("s", "u") == {"ok": True}
    assert completions.calls[1]["messages"][-1]["role"] == "user"


def test_two_bad_replies_raise_hebrew():
    client, _ = _client(["nope", ""])
    with pytest.raises(ModelError, match="JSON"):
        client.complete_json("s", "u")


def test_context_overflow_does_not_step_down():
    client, completions = _client([_bad_request("maximum context length exceeded")])
    with pytest.raises(ModelError, match="ארוך"):
        client.complete_json("s", "u", {"type": "object"})
    assert len(completions.calls) == 1


def test_jdbc_url_and_completions_suffix_are_normalised():
    settings = Settings(_env_file=None, database_url="jdbc:postgresql://db:5432/spear",
                        llm_base_url="http://m:8000/v1/chat/completions")
    assert settings.database_url == "postgresql://db:5432/spear"
    assert settings.llm_base_url == "http://m:8000/v1"

class FakeLLM:
    def __init__(self, reply=None, error=None):
        self.reply = reply or {}
        self.error = error
        self.calls = []

    def complete_json(self, system, user, schema=None, meta=None):
        self.calls.append((system, user, schema))
        if self.error:
            raise self.error
        if meta is not None:
            meta.update(model="fake", rung="json_schema", attempts=1, seconds=0.1,
                        prompt_tokens=100, completion_tokens=20)
        return dict(self.reply)

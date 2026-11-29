class FakeLLM:
    def __init__(self, reply=None, error=None):
        self.reply = reply or {}
        self.error = error
        self.calls = []

    def complete_json(self, system, user, schema=None):
        self.calls.append((system, user, schema))
        if self.error:
            raise self.error
        return dict(self.reply)

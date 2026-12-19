"""Use Chat Loco's selected model for Java's bounded model callbacks."""

import json

from client import stream_chat


class ModelHost:
    def __init__(self, base_url, config, model, api, trace=None):
        self.base_url = base_url
        self.config = config
        self.model = model
        self.api = api
        self.trace = trace
        self.calls = 0

    def __call__(self, messages: list[dict]) -> str:
        self.calls += 1
        number = self.calls
        def request(payload):
            if self.trace is not None:
                self.trace(f"request #{number}", json.dumps({
                    "host": self.api.host if self.api is not None else self.base_url,
                    "payload": payload,
                }, ensure_ascii=False, indent=2))

        parts = []
        try:
            for kind, content in stream_chat(self.base_url, messages, self.config,
                                             self.model, api=self.api,
                                             on_request=request):
                if kind == "content":
                    parts.append(content)
        except Exception as exc:
            if self.trace is not None:
                self.trace(f"error #{number}", str(exc))
            raise
        reply = "".join(parts)
        if self.trace is not None:
            self.trace(f"result #{number}", reply or "(empty response)")
        return reply

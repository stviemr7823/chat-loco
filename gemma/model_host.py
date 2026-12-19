"""Use Chat Loco's selected model for Java's bounded model callbacks."""

from client import stream_chat


class ModelHost:
    def __init__(self, base_url, config, model, api):
        self.base_url = base_url
        self.config = config
        self.model = model
        self.api = api

    def __call__(self, messages: list[dict]) -> str:
        parts = []
        for kind, content in stream_chat(self.base_url, messages, self.config,
                                         self.model, api=self.api):
            if kind == "content":
                parts.append(content)
        return "".join(parts)

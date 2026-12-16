from PySide6.QtCore import QObject, Signal
from options import ChatConfig
from client import stream_chat


class ChatWorker(QObject):
    token_received = Signal(str, str)
    finished = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, base_url: str, messages: list[dict[str, str]], config: ChatConfig, model: str | None = None):
        super().__init__()
        self.base_url = base_url
        self.messages = messages
        self._cancelled = False
        self.model = model
        self.config = config

    def cancel(self):
        self._cancelled = True

    def run(self):
        parts = []
        try:
            for kind, text in stream_chat(
                    self.base_url,
                    self.messages,
                    self.config,
                    self.model,
                    should_stop=lambda: self._cancelled,
            ):
                if self._cancelled:
                    break
                if kind == "content":
                    parts.append(text)
                elif kind == "reasoning" and not self.config.show_thinking:
                    continue
                self.token_received.emit(kind, text)
                self.finished.emit("".join(parts))
        except Exception as exc:
            if not self._cancelled:
                self.error_occurred.emit(str(exc))


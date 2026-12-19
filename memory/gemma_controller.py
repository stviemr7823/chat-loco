"""All Java bridge and model work stays on a single Qt worker thread."""

from PySide6.QtCore import QObject, QThread, Signal, Slot

from client import stream_chat
from memory.gemma_backend import GemmaBackend


class _Worker(QObject):
    ready = Signal()
    answered = Signal(object)
    session_started = Signal()
    failed = Signal(str, str)
    closed = Signal()

    def __init__(self, command, cwd, timeout, base_url, config, model, api):
        super().__init__()
        self.command = command
        self.cwd = cwd
        self.timeout = timeout
        self.base_url = base_url
        self.config = config
        self.model = model
        self.api = api
        self.backend = None

    def _model_call(self, messages):
        parts = []
        for kind, content in stream_chat(self.base_url, messages, self.config,
                                         self.model, api=self.api):
            if kind == "content":
                parts.append(content)
        return "".join(parts)

    @Slot()
    def open(self):
        try:
            self.backend = GemmaBackend(self.command, timeout=self.timeout, cwd=self.cwd)
            self.ready.emit()
        except Exception as exc:
            self.failed.emit("open", str(exc))
            self.close()

    @Slot(str)
    def turn(self, text):
        try:
            self.answered.emit(self.backend.turn(text, self._model_call))
        except Exception as exc:
            self.failed.emit("turn", str(exc))

    @Slot()
    def new_session(self):
        try:
            self.backend.new_session(self._model_call)
            self.session_started.emit()
        except Exception as exc:
            self.failed.emit("new_session", str(exc))

    @Slot(object, object, object)
    def set_model(self, config, model, api):
        self.new_session()
        self.config, self.model, self.api = config, model, api

    @Slot()
    def close(self):
        try:
            if self.backend:
                self.backend.close()
                self.backend = None
        except Exception as exc:
            self.failed.emit("close", str(exc))
        finally:
            self.closed.emit()


class GemmaController(QObject):
    ready = Signal()
    answered = Signal(object)
    session_started = Signal()
    failed = Signal(str, str)
    stopped = Signal()
    _turn = Signal(str)
    _session = Signal()
    _model = Signal(object, object, object)
    _close = Signal()

    def __init__(self, command, cwd, timeout, base_url, config, model, api, parent):
        super().__init__(parent)
        self.thread = QThread(self)
        self.worker = _Worker(command, cwd, timeout, base_url, config, model, api)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.open)
        self._turn.connect(self.worker.turn)
        self._session.connect(self.worker.new_session)
        self._model.connect(self.worker.set_model)
        self._close.connect(self.worker.close)
        self.worker.ready.connect(self.ready)
        self.worker.answered.connect(self.answered)
        self.worker.session_started.connect(self.session_started)
        self.worker.failed.connect(self.failed)
        self.worker.closed.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.stopped)

    def start(self):
        self.thread.start()

    def turn(self, text):
        self._turn.emit(text)

    def new_session(self):
        self._session.emit()

    def set_model(self, config, model, api):
        self._model.emit(config, model, api)

    def shutdown(self):
        if self.thread.isRunning():
            self._close.emit()

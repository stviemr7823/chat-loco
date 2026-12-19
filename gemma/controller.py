"""Qt facade: one worker owns the Java process and all its model calls."""

from PySide6.QtCore import QObject, QThread, Signal, Slot

from .model_host import ModelHost
from .process import GemmaProcess


class _Worker(QObject):
    ready = Signal()
    answered = Signal(object)
    session_started = Signal()
    failed = Signal(str, str)
    closed = Signal()
    model_exchange = Signal(str, str)

    def __init__(self, settings, host):
        super().__init__()
        self.settings = settings
        self.host = host
        self.host.trace = self.model_exchange.emit
        self.process = None

    @Slot()
    def open(self):
        try:
            self.process = GemmaProcess(list(self.settings.command), self.settings.cwd,
                                        self.settings.timeout)
            self.ready.emit()
        except Exception as exc:
            self.failed.emit("open", str(exc))
            self.close()

    @Slot(str)
    def turn(self, text):
        try:
            self.answered.emit(self.process.turn(text, self.host))
        except Exception as exc:
            self.failed.emit("turn", str(exc))
            self.close(force=True)

    @Slot()
    def new_session(self):
        try:
            self.process.new_session(self.host)
            self.session_started.emit()
        except Exception as exc:
            self.failed.emit("new_session", str(exc))
            self.close(force=True)

    @Slot(object)
    def set_model(self, host):
        try:
            self.process.new_session(self.host)
            host.trace = self.model_exchange.emit
            self.host = host
            self.session_started.emit()
        except Exception as exc:
            self.failed.emit("new_session", str(exc))
            self.close(force=True)

    @Slot()
    def close(self, force=False):
        try:
            if self.process is not None:
                self.process.close(force=force)
                self.process = None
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
    model_exchange = Signal(str, str)
    _turn = Signal(str)
    _session = Signal()
    _model = Signal(object)
    _close = Signal()

    def __init__(self, settings, base_url, config, model, api, parent):
        super().__init__(parent)
        self.base_url = base_url
        self.thread = QThread(self)
        self.worker = _Worker(settings, ModelHost(base_url, config, model, api))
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
        self.worker.model_exchange.connect(self.model_exchange)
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
        self._model.emit(ModelHost(self.base_url, config, model, api))

    def shutdown(self):
        if self.thread.isRunning():
            self._close.emit()

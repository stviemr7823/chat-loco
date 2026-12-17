"""Keep one memory backend and its SQLite connection on a dedicated Qt thread."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot

from memory.memory_backend import MemoryBackend


class _BackendWorker(QObject):
    ready = Signal(str)
    prepared = Signal(object, str)
    recorded = Signal()
    session_started = Signal()
    failed = Signal(str, str)
    closed = Signal()

    def __init__(self, factory: Callable[[], MemoryBackend]):
        super().__init__()
        self.factory = factory
        self.backend: MemoryBackend | None = None

    @Slot()
    def open(self):
        try:
            self.backend = self.factory()
            self.ready.emit(self.backend.label)
        except Exception as exc:
            self.failed.emit("open", str(exc))
            self.close()

    @Slot(str)
    def prepare(self, text: str):
        try:
            messages, evidence = self.backend.prepare(text)
            self.prepared.emit(messages, evidence)
        except Exception as exc:
            self.failed.emit("prepare", str(exc))

    @Slot(str)
    def record_reply(self, reply: str):
        try:
            self.backend.record_reply(reply)
            self.recorded.emit()
        except Exception as exc:
            self.failed.emit("record_reply", str(exc))

    @Slot()
    def new_session(self):
        try:
            self.backend.new_session()
            self.session_started.emit()
        except Exception as exc:
            self.failed.emit("new_session", str(exc))

    @Slot()
    def close(self):
        try:
            if self.backend is not None:
                self.backend.close()
                self.backend = None
        except Exception as exc:
            self.failed.emit("close", str(exc))
        finally:
            self.closed.emit()


class MemoryController(QObject):
    """Send operations to a persistent worker; all result signals arrive on the GUI thread."""

    ready = Signal(str)
    prepared = Signal(object, str)
    recorded = Signal()
    session_started = Signal()
    failed = Signal(str, str)
    stopped = Signal()

    _prepare = Signal(str)
    _record_reply = Signal(str)
    _new_session = Signal()
    _close = Signal()

    def __init__(self, factory: Callable[[], MemoryBackend], parent: QObject):
        super().__init__(parent)
        self._stopping = False
        self.thread = QThread(self)
        self.worker = _BackendWorker(factory)
        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.open)
        self._prepare.connect(self.worker.prepare)
        self._record_reply.connect(self.worker.record_reply)
        self._new_session.connect(self.worker.new_session)
        self._close.connect(self.worker.close)
        self.worker.ready.connect(self.ready)
        self.worker.prepared.connect(self.prepared)
        self.worker.recorded.connect(self.recorded)
        self.worker.session_started.connect(self.session_started)
        self.worker.failed.connect(self.failed)
        self.worker.closed.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.stopped)

    def start(self):
        self.thread.start()

    def prepare(self, text: str):
        self._prepare.emit(text)

    def record_reply(self, reply: str):
        self._record_reply.emit(reply)

    def new_session(self):
        self._new_session.emit()

    def shutdown(self):
        if not self._stopping and self.thread.isRunning():
            self._stopping = True
            self._close.emit()

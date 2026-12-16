from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import QDialog, QLabel, QProgressBar, QVBoxLayout, QWidget, QApplication
from client import load_model


class _ModelLoadWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, base_url: str, model_id: str):
        super().__init__()
        self.base_url = base_url
        self.model_id = model_id

    def run(self):
        try:
            load_model(self.base_url, self.model_id)
            self.finished.emit(self.model_id)
        except Exception as exc:
            self.failed.emit(str(exc))


def switch_model_with_dialog(
    parent: QWidget,
    base_url: str,
    model_id: str,
    on_success,
    on_error,
):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Switching Model")
    dialog.setWindowModality(Qt.WindowModal)
    dialog.setMinimumWidth(420)

    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel(f"Loading model: {model_id}..."))
    bar = QProgressBar()
    bar.setRange(0, 0)
    layout.addWidget(bar)
    dialog.show()

    thread = QThread(parent)
    worker = _ModelLoadWorker(base_url, model_id)
    worker.moveToThread(thread)

    def handle_success(loaded_id: str):
        dialog.accept()
        thread.quit()
        on_success(loaded_id)

    def handle_error(err_msg: str):
        dialog.reject()
        thread.quit()
        on_error(err_msg)

    thread.started.connect(worker.run)
    worker.finished.connect(handle_success, Qt.QueuedConnection)
    worker.failed.connect(handle_error, Qt.QueuedConnection)
    thread.finished.connect(worker.deleteLater)
    thread.finished.connect(thread.deleteLater)

    parent._model_load_thread = thread
    parent._model_load_worker = worker
    parent._model_load_dialog = dialog

    thread.start()

class ModelSwitcher(QObject):
    def __init__(self, parent, base_url, model_id, on_success, on_error):
        super().__init__(parent)
        self._on_success = on_success
        self._on_error = on_error

        self.dialog = QDialog(parent)
        self.dialog.setWindowTitle("Switching Model")
        self.dialog.setWindowModality(Qt.WindowModal)
        self.dialog.setMinimumWidth(420)

        layout = QVBoxLayout(self.dialog)
        layout.addWidget(QLabel(f"Loading model: {model_id}..."))
        bar = QProgressBar()
        bar.setRange(0, 0)
        layout.addWidget(bar)
        self.dialog.show()

        self.thread = QThread(self)   # see note on naming below
        self.worker = _ModelLoadWorker(base_url, model_id)
        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._handle_success)
        self.worker.failed.connect(self._handle_error)
        # ...cleanup connections...

    def start(self):
        self.dialog.show()
        self.thread.start()

    def _handle_success(self, loaded_id):
        self.dialog.accept()
        self.thread.quit()
        self._on_success(loaded_id)

    def _handle_error(self, err_msg):
        self.dialog.reject()
        self.thread.quit()
        self._on_error(err_msg)

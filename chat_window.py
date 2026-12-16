import sys

from shiboken6 import isValid

from worker import ChatWorker
from PySide6.QtGui import QAction, QTextCursor
from PySide6.QtCore import QThread
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMainWindow,
    QTextEdit, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.base_url = "http://127.0.0.1:8080"
        self.setWindowTitle("ChatLoco")
        self.resize(640, 480)
        self.name = "User"
        self.messages: list[dict[str, str]] = []

        central_widget = QWidget()
        main_layout = QVBoxLayout(central_widget)

        self.text_area = QTextEdit()
        self.text_area.setPlaceholderText("Multi-line text area...")
        self.text_area.setReadOnly(True)
        self.text_field = QLineEdit()
        self.text_field.setPlaceholderText("Single-line text field...")
        self.button = QPushButton("Send")
        self.button.clicked.connect(self.send_message)
        self.text_field.returnPressed.connect(self.send_message)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(self.text_field)
        bottom_row.addWidget(self.button)

        main_layout.addWidget(self.text_area)
        main_layout.addLayout(bottom_row)

        self.setCentralWidget(central_widget)

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.close)
        button_action2 = QAction("button_action2", self)
        button_action2.triggered.connect(self.menu_action)
        quit_action.setShortcut("Ctrl+Q")

        menu = self.menuBar()

        file_menu = menu.addMenu("&File")
        file_menu.addAction(quit_action)

        options_menu = menu.addMenu("&Options")
        options_menu.addAction(button_action2)

    def on_token_received(self, token: str):
        cursor = self.text_area.textCursor()
        self.text_area.setTextCursor(cursor)
        self.text_area.ensureCursorVisible()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(token)

    def on_stream_finished(self, full_reply: str):
        self.messages.append({"role": "assistant", "content": full_reply})
        self._set_input_enabled(True)

    def on_stream_error(self, message: str):
        self.text_area.append(f"[Error: {message}]")
        self._set_input_enabled(True)

    def menu_action(self):
        print("click")

    def closeEvent(self, event):
        worker = getattr(self, "worker", None)
        thread = getattr(self, "thread", None)
        if worker is not None and isValid(worker):
            worker.cancel()
        if isinstance(thread, QThread) and isValid(thread) and thread.isRunning():
            thread.quit()
            thread.wait(3000)
        super().closeEvent(event)

    def _set_input_enabled(self, enabled: bool):
        self.text_field.setEnabled(enabled)
        self.button.setEnabled(enabled)
        if enabled:
            self.text_field.setFocus()

    def send_message(self):
        message = self.text_field.text().strip()
        if not message:
            return
        self.text_area.append(self.name + "> "+ message)
        self.text_field.clear()

        self.messages.append({"role": "user", "content": message})
        self.thread = QThread(self)
        self.worker = ChatWorker(self.base_url, list(self.messages))
        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.run)
        self.worker.token_received.connect(self.on_token_received)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.finished.connect(self.on_stream_finished)
        self.thread.finished.connect(self.thread.deleteLater)
        self.worker.error_occurred.connect(self.on_stream_error)
        self.worker.error_occurred.connect(self.thread.quit)
        self.text_area.append(f"Loco> ")
        self.thread.start()



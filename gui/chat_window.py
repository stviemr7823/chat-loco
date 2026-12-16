
from client import fetch_models
from model_switcher import ModelSwitcher
from shiboken6 import isValid

from worker import ChatWorker
from PySide6.QtGui import QAction, QTextCursor, QActionGroup, QTextCharFormat, QColor
from PySide6.QtCore import QThread, QSettings
from PySide6.QtWidgets import (
    QLineEdit,
    QMainWindow,
    QTextEdit, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QMessageBox, QDialog, QFormLayout, QDialogButtonBox,
)

from memory.memory_backend import MemoryBackend, MiniGemmaBackend, ProcessBackend
from gui.options import ChatConfig, OptionsDialog
from gui.memory_dialog import MemorySettingsDialog
import shlex



class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.base_url = "http://127.0.0.1:9931"
        self.setWindowTitle("ChatLoco")
        self.resize(640, 480)
        self.settings = QSettings()
        self.name = self.settings.value("user_name", "User", type=str)
        self.messages: list[dict[str, str]] = []
        self.config = ChatConfig()
        self.current_model: str | None = None
        self.backend: MemoryBackend | None = None
        self._memory_actions: dict[str, QAction] = {}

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
        self.button = QPushButton("Send")
        self.button.clicked.connect(self.send_message)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_message)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(self.text_field, 1)
        bottom_row.addWidget(self.button)
        bottom_row.addWidget(self.stop_button)

        main_layout.addWidget(self.text_area)
        main_layout.addLayout(bottom_row)

        self.setCentralWidget(central_widget)

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.close)
        settings_action = QAction("Model Settings", self)
        settings_action.triggered.connect(self.open_options)
        quit_action.setShortcut("Ctrl+Q")
        name_action = QAction("User Name...", self)
        name_action.triggered.connect(self.open_name_dialog)

        menu = self.menuBar()
        file_menu = menu.addMenu("&File")
        file_menu.addAction(quit_action)

        options_menu = menu.addMenu("&Options")
        options_menu.addAction(settings_action)
        options_menu.addAction(name_action)

        self.models_menu = menu.addMenu("&Models")
        self.model_action_group = QActionGroup(self)
        self.model_action_group.setExclusive(True)
        self.refresh_models()

        memory_menu = menu.addMenu("&Memory")
        self.memory_group = QActionGroup(self)
        self.memory_group.setExclusive(True)
        for label, kind in (("Off (plain chat)", "off"), ("Mini Gemma", "mini"),
                            ("Full Gemma", "full")):
            act = QAction(label, self)
            act.setCheckable(True)
            act.setChecked(kind == "off")
            act.triggered.connect(lambda checked=False, k=kind: self._set_backend(k))
            self.memory_group.addAction(act)
            memory_menu.addAction(act)
            self._memory_actions[kind] = act

        full_action = QAction("Full Gemma", self)
        full_action.setEnabled(False)
        memory_menu.addAction(full_action)
        memory_menu.addSeparator()
        mini_settings = QAction("Mini Gemma Settings...", self)
        mini_settings.triggered.connect(self.open_memory_settings)
        memory_menu.addAction(mini_settings)
        new_session_action = QAction("New Session", self)
        new_session_action.triggered.connect(self.new_session)
        memory_menu.addAction(new_session_action)

    def on_token_received(self, kind: str, token: str):
        cursor = self.text_area.textCursor()
        cursor.movePosition(QTextCursor.End)
        fmt = QTextCharFormat()
        if kind == "stats":
            fmt.setForeground(QColor("gray"))
            token = "\n" + token
        elif kind == "reasoning":
            fmt.setForeground(QColor("gray"))
            fmt.setFontItalic(True)
        elif self._last_kind == "reasoning":
            cursor.insertText("\n\n")
        cursor.insertText(token, fmt)
        self._last_kind = kind
        self.text_area.setTextCursor(cursor)
        self.text_area.setCurrentCharFormat(QTextCharFormat())
        self.text_area.ensureCursorVisible()

    def on_stream_finished(self, full_reply: str):
        if self.backend is not None:
            if full_reply:
                self.backend.record_reply(full_reply)
        elif full_reply:
            self.messages.append({"role": "assistant", "content": full_reply})
        elif self.messages and self.messages[-1]["role"] == "user":
            self.messages.pop()
        if self._stopped:
            self.text_area.append("[stopped]")
        self._set_input_enabled(True)

    def on_stream_error(self, message: str):
        self.text_area.append(f"[Error: {message}]")
        if self.backend is None and self.messages and self.messages[-1]["role"] == "user":
            self.messages.pop()
        self._set_input_enabled(True)

    def open_name_dialog(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Your Name")
        field = QLineEdit(self.name)
        form = QFormLayout(dialog)
        form.addRow("Display name:", field)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            self.name = field.text().strip() or "User"
            self.settings.setValue("user_name", self.name)

    def closeEvent(self, event):
        worker = getattr(self, "worker", None)
        thread = getattr(self, "chat_thread", None)
        if worker is not None and isValid(worker):
            worker.cancel()
        if isinstance(thread, QThread) and isValid(thread) and thread.isRunning():
            thread.quit()
            thread.wait(3000)
        if self.backend is not None:
            self.backend.close()
        super().closeEvent(event)

    def _set_input_enabled(self, enabled: bool):
        self.text_field.setEnabled(enabled)
        self.button.setEnabled(enabled)
        self.stop_button.setEnabled(not enabled)
        if enabled:
            self.text_field.setFocus()

    def send_message(self):
        message = self.text_field.text().strip()
        if not message:
            return
        if self.backend is not None:
            try:
                to_send, evidence = self.backend.prepare(message)
            except Exception as exc:
                QMessageBox.warning(self, "Memory Error", str(exc))
                return
        else:
            self.messages.append({"role": "user", "content": message})
            to_send, evidence = list(self.messages), ""

        self.text_area.append(f"{self.name}> {message}")
        self.text_field.clear()
        if self.backend is not None:
            self._append_note("[memory evidence]\n" + (evidence or "(none)"))

        self.chat_thread = QThread(self)
        self.worker = ChatWorker(self.base_url, to_send, self.config, model=self.current_model)
        self.worker.moveToThread(self.chat_thread)

        self.chat_thread.started.connect(self.worker.run)
        self.worker.token_received.connect(self.on_token_received)
        self.worker.finished.connect(self.chat_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker.finished.connect(self.on_stream_finished)
        self.chat_thread.finished.connect(self.chat_thread.deleteLater)
        self.worker.error_occurred.connect(self.on_stream_error)
        self.worker.error_occurred.connect(self.worker.deleteLater)
        self.worker.error_occurred.connect(self.chat_thread.quit)
        self._last_kind = None
        self._stopped = False
        label = (self.current_model or "Loco")[:10]
        self.text_area.append(f"{label}> ")
        self._set_input_enabled(False)
        self.chat_thread.start()

    def stop_message(self):
        self._stopped = True
        self.stop_button.setEnabled(False)  # ignore repeat clicks
        worker = getattr(self, "worker", None)
        if worker is not None and isValid(worker):
            worker.cancel()

    def open_options(self):
        dialog = OptionsDialog(self.config, self)
        if dialog.exec():
            self.config = dialog.get_config()

    def refresh_models(self):
        self.models_menu.clear()
        for action in self.model_action_group.actions():
            self.model_action_group.removeAction(action)

        refresh_action = QAction("Refresh Model List", self)
        refresh_action.triggered.connect(self.refresh_models)
        self.models_menu.addAction(refresh_action)
        self.models_menu.addSeparator()

        try:
            model_ids = fetch_models(self.base_url)
        except Exception as exc:
            err_action = QAction(f"(Failed to load list: {exc})", self)
            err_action.setEnabled(False)
            self.models_menu.addAction(err_action)
            return

        for model_id in model_ids:
            act = QAction(model_id, self)
            act.setCheckable(True)
            act.setChecked(model_id == self.current_model)
            act.triggered.connect(lambda checked=False, m=model_id: self._on_select_model(m))
            self.model_action_group.addAction(act)
            self.models_menu.addAction(act)

    def _on_select_model(self, model_id: str):
        if model_id == self.current_model:
            return

        def on_loaded(loaded_id: str):
            self.current_model = loaded_id
            self.messages.clear()
            if self.backend is not None:
                self.backend.new_session()
            self.text_area.append(f"\n[Switched model to {loaded_id} — history cleared]")

        def on_fail(err_msg: str):
            self.model_action_group.setExclusive(False)
            for act in self.model_action_group.actions():
                act.setChecked(act.text() == self.current_model)
            self.model_action_group.setExclusive(True)
            QMessageBox.warning(self, "Model Load Error", f"Could not load '{model_id}':\n{err_msg}")

        self.switcher = ModelSwitcher(self, self.base_url, model_id, on_loaded, on_fail)
        self.switcher.start()

    def _mini_settings(self) -> tuple[str, str]:
        return (
            self.settings.value("mini_gemma/repo", "~/PycharmProjects/mini-gemma", type=str),
            self.settings.value("mini_gemma/db",
                                "~/.local/share/mini-gemma/chatloco-test.sqlite3", type=str),
        )

    def _set_backend(self, kind: str):
        if self.backend is not None:
            self.backend.close()
            self.backend = None
        self.messages.clear()
        if kind == "off":
            self.text_area.append("\n[Memory off — history cleared]")
            return
        try:
            if kind == "mini":
                self.backend = MiniGemmaBackend(*self._mini_settings())
            else:
                command = self.settings.value("full_gemma/command", "", type=str).strip()
                if not command:
                    raise ValueError("No command set. Add a [full_gemma] section with "
                                     "command=... to ChatLoco.conf")
                self.backend = ProcessBackend(shlex.split(command))
        except Exception as exc:
            QMessageBox.warning(self, "Memory Error", f"Could not start {kind} backend:\n{exc}")
            self._memory_actions["off"].setChecked(True)
            self.text_area.append("\n[Memory off — history cleared]")
            return
        self.text_area.append(f"\n[Memory: {self.backend.label} — new session]")

    def open_memory_settings(self):
        dialog = MemorySettingsDialog(*self._mini_settings(), parent=self)
        if dialog.exec():
            repo, db = dialog.values()
            self.settings.setValue("mini_gemma/repo", repo)
            self.settings.setValue("mini_gemma/db", db)
            if isinstance(self.backend, MiniGemmaBackend):
                self._set_backend("mini")

    def new_session(self):
        if self.backend is not None:
            self.backend.new_session()
        self.messages.clear()
        self.text_area.append("\n[New session" + (" — memory kept]" if self.backend else "]"))

    def _append_note(self, text: str):
        self.text_area.append("")
        cursor = self.text_area.textCursor()
        cursor.movePosition(QTextCursor.End)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor("gray"))
        cursor.insertText(text, fmt)
        self.text_area.setTextCursor(cursor)
        self.text_area.setCurrentCharFormat(QTextCharFormat())




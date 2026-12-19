
from client import fetch_models
from gui.log_view import LogView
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

from memory.memory_backend import MiniGemmaBackend
from memory.async_backend import MemoryController
from memory.gemma_controller import GemmaController
from gui.options import ChatConfig, OptionsDialog
from gui.memory_dialog import MemorySettingsDialog, FullGemmaSettingsDialog
import shlex
from time import monotonic
from api_models import SUPPORTED, build, load_entries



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
        self.api_model = None
        self._api_actions: dict[str, QAction] = {}
        self.backend: MemoryController | None = None
        self.gemma: GemmaController | None = None
        self._pending_memory_kind: str | None = None
        self._closing = False
        self._waiting_chat = False
        self._memory_actions: dict[str, QAction] = {}
        self.log_view = LogView(self)
        self._memory_prepare_started: float | None = None
        self._memory_record_started: float | None = None
        self._visible_reply_parts: list[str] = []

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
        self.api_menu = options_menu.addMenu("API Models")
        self.api_group = QActionGroup(self)
        self.api_group.setExclusive(True)
        self.refresh_api_menu()
        log_action = QAction("View Log", self)
        log_action.triggered.connect(self.open_log)
        options_menu.addAction(log_action)


        self.models_menu = menu.addMenu("&Models")
        self.model_action_group = QActionGroup(self)
        self.model_action_group.setExclusive(True)
        self.refresh_models()

        memory_menu = menu.addMenu("&Memory")
        self.memory_menu = memory_menu
        self.memory_group = QActionGroup(self)
        self.memory_group.setExclusive(True)
        for label, kind in (("Off (plain chat)", "off"), ("Mini Gemma", "mini"),
                            ("Full Gemma (Java turn bridge)", "full")):
            act = QAction(label, self)
            act.setCheckable(True)
            act.setChecked(kind == "off")
            act.triggered.connect(lambda checked=False, k=kind: self._set_backend(k))
            self.memory_group.addAction(act)
            memory_menu.addAction(act)
            self._memory_actions[kind] = act

        memory_menu.addSeparator()
        mini_settings = QAction("Mini Gemma Settings...", self)
        mini_settings.triggered.connect(self.open_memory_settings)
        memory_menu.addAction(mini_settings)
        full_settings = QAction("Full Gemma Settings...", self)
        full_settings.triggered.connect(self.open_full_gemma_settings)
        memory_menu.addAction(full_settings)
        new_session_action = QAction("New Session", self)
        new_session_action.triggered.connect(self.new_session)
        memory_menu.addAction(new_session_action)

    def on_token_received(self, kind: str, token: str):
        if kind == "content":
            self._visible_reply_parts.append(token)
        cursor = self.text_area.textCursor()
        cursor.movePosition(QTextCursor.End)
        fmt = QTextCharFormat()
        if kind == "stats":
            self._log("Model statistics", token)
            return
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
        if self._stopped:
            self._log("Assistant (stopped)", full_reply)
            # The user turn remains, but the interrupted assistant text is incomplete.
            self.text_area.append("[stopped]")
            if not self._closing:
                self._set_input_enabled(True)
            return
        self._log("Assistant", full_reply)
        if self.backend is not None:
            if full_reply:
                self._memory_record_started = monotonic()
                self.backend.record_reply(full_reply)
                return  # wait for the memory write before accepting another turn
        elif full_reply:
            self.messages.append({"role": "assistant", "content": full_reply})
        elif self.messages and self.messages[-1]["role"] == "user":
            self.messages.pop()
        if not self._closing:
            self._set_input_enabled(True)

    def on_stream_error(self, message: str):
        if self._visible_reply_parts:
            self._log("Assistant (incomplete)", "".join(self._visible_reply_parts))
        self._log("Model error", message)
        self.text_area.append(f"[Error: {message}]")
        if self.backend is None and self.messages and self.messages[-1]["role"] == "user":
            self.messages.pop()
        if not self._closing:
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
        thread = getattr(self, "chat_thread", None)
        if ((isinstance(thread, QThread) and isValid(thread) and thread.isRunning())
                or (self.backend is not None and self.backend.thread.isRunning())
                or (self.gemma is not None and self.gemma.thread.isRunning())):
            event.ignore()
            self._closing = True
            self._begin_shutdown()
            return
        super().closeEvent(event)

    def _begin_shutdown(self):
        thread = getattr(self, "chat_thread", None)
        if isinstance(thread, QThread) and isValid(thread) and thread.isRunning():
            worker = getattr(self, "worker", None)
            if worker is not None and isValid(worker):
                worker.cancel()
            if not self._waiting_chat:
                self._waiting_chat = True
                thread.finished.connect(self._begin_shutdown)
            return
        if self.backend is not None and self.backend.thread.isRunning():
            self.backend.shutdown()
            return
        if self.gemma is not None and self.gemma.thread.isRunning():
            self.gemma.shutdown()
            return
        self.close()

    def _set_input_enabled(self, enabled: bool):
        self.text_field.setEnabled(enabled)
        self.button.setEnabled(enabled)
        self.stop_button.setEnabled(not enabled)
        self.memory_menu.setEnabled(enabled)
        self.models_menu.setEnabled(enabled)
        self.api_menu.setEnabled(enabled)
        if enabled:
            self.text_field.setFocus()

    def send_message(self):
        message = self.text_field.text().strip()
        if not message:
            return
        self._log(self.name, message)
        if self.gemma is not None:
            self.text_area.append(f"{self.name}> {message}")
            self.text_field.clear()
            self._set_input_enabled(False)
            self.stop_button.setEnabled(False)
            self.gemma.turn(message)
            return
        if self.backend is not None:
            self.text_area.append(f"{self.name}> {message}")
            self.text_field.clear()
            self._set_input_enabled(False)
            self.stop_button.setEnabled(False)
            self._memory_prepare_started = monotonic()
            self.backend.prepare(message)
            return
        else:
            self.messages.append({"role": "user", "content": message})
            to_send, evidence = list(self.messages), ""

        self.text_area.append(f"{self.name}> {message}")
        self.text_field.clear()
        self._start_chat(to_send)

    def _on_memory_prepared(self, messages, evidence):
        if self._closing:
            return
        elapsed = (monotonic() - self._memory_prepare_started) if self._memory_prepare_started is not None else None
        self._memory_prepare_started = None
        duration = f" in {elapsed:.3f}s" if elapsed is not None else ""
        self._log("Memory prepare", f"{len(messages)} model messages; {len(evidence)} evidence characters{duration}")
        self._log("Memory evidence", evidence or "(none)")
        self._start_chat(messages)

    def _start_chat(self, to_send):

        self.chat_thread = QThread(self)
        self.worker = ChatWorker(self.base_url, to_send, self.config,
                                 model=self.current_model, api=self.api_model)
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
        self._visible_reply_parts = []
        label = (self.api_model.label if self.api_model else self.current_model or "Loco")[:16]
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

    def open_log(self):
        self.log_view.show()
        self.log_view.raise_()
        self.log_view.activateWindow()

    def _log(self, label: str, text: str):
        self.log_view.append_entry(label, text)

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
        if model_id == self.current_model and self.api_model is None:
            return

        def on_loaded(loaded_id: str):
            self.current_model = loaded_id
            self.api_model = None
            self._sync_api_check()
            self.messages.clear()
            if self.backend is not None:
                self.backend.new_session()
                self._set_input_enabled(False)
                self.stop_button.setEnabled(False)
            if self.gemma is not None:
                self.gemma.set_model(self.config, self.current_model, self.api_model)
                self._set_input_enabled(False)
                self.stop_button.setEnabled(False)
            self.text_area.append(f"\n[Switched model to {loaded_id} — history cleared]")

        def on_fail(err_msg: str):
            self.model_action_group.setExclusive(False)
            for act in self.model_action_group.actions():
                act.setChecked(act.text() == self.current_model)
            self.model_action_group.setExclusive(True)
            self._sync_local_checks()
            QMessageBox.warning(self, "Model Load Error", f"Could not load '{model_id}':\n{err_msg}")

        self.switcher = ModelSwitcher(self, self.base_url, model_id, on_loaded, on_fail)
        self.switcher.start()

    def _mini_settings(self) -> tuple[object, object]:
        return (
            self.settings.value("mini_gemma/repo", "~/PycharmProjects/mini-gemma", type=str),
            self.settings.value("mini_gemma/db",
                                "~/.local/share/mini-gemma/chatloco-test.sqlite3", type=str),
        )

    def _set_backend(self, kind: str):
        self._log("Memory", f"Switch requested: {kind}")
        self._pending_memory_kind = kind
        self._set_input_enabled(False)
        self.stop_button.setEnabled(False)
        if self.gemma is not None:
            self.gemma.shutdown()
            return
        if self.backend is not None:
            self.backend.shutdown()
            return
        self._activate_backend(kind)

    def _activate_backend(self, kind: str):
        self.messages.clear()
        if kind == "off":
            self._pending_memory_kind = None
            self._log("Memory", "Off; chat history cleared")
            self.text_area.append("\n[Memory off — history cleared]")
            self._set_input_enabled(True)
            return
        try:
            if kind == "mini":
                repo, db = self._mini_settings()
                factory = lambda: MiniGemmaBackend(repo, db)
            elif kind == "full":
                command = self.settings.value("full_gemma/command", "", type=str).strip()
                if not command:
                    raise ValueError("Set the Java runner in Memory → Full Gemma Settings...")
                argv = shlex.split(command)
                cwd = self.settings.value("full_gemma/cwd", "", type=str).strip()
                timeout = self.settings.value("full_gemma/timeout", 180, type=int)
                self.gemma = GemmaController(argv, cwd or None, timeout,
                                             self.base_url, self.config,
                                             self.current_model, self.api_model, self)
                self.gemma.ready.connect(lambda: self._on_memory_ready("Gemma"))
                self.gemma.answered.connect(self._on_gemma_answered)
                self.gemma.session_started.connect(self._on_memory_session_started)
                self.gemma.failed.connect(self._on_memory_failed)
                self.gemma.stopped.connect(self._on_gemma_stopped)
                self.gemma.start()
                return
            else:
                raise ValueError(f"Unknown memory backend: {kind}")
            self.backend = MemoryController(factory, self)
            self.backend.ready.connect(self._on_memory_ready)
            self.backend.prepared.connect(self._on_memory_prepared)
            self.backend.recorded.connect(self._on_memory_recorded)
            self.backend.session_started.connect(self._on_memory_session_started)
            self.backend.failed.connect(self._on_memory_failed)
            self.backend.stopped.connect(self._on_memory_stopped)
            self.backend.start()
        except Exception as exc:
            self._log("Memory error", f"activate {kind}: {exc}")
            QMessageBox.warning(self, "Memory Error", f"Could not start {kind} backend:\n{exc}")
            self._memory_actions["off"].setChecked(True)
            self._pending_memory_kind = None
            self.text_area.append("\n[Memory off — history cleared]")
            self._set_input_enabled(True)

    def _on_memory_ready(self, label: str):
        self._pending_memory_kind = None
        self._log("Memory", f"{label} ready; new session")
        self.text_area.append(f"\n[Memory: {label} — new session]")
        if not self._closing:
            self._set_input_enabled(True)

    def _on_memory_recorded(self):
        elapsed = (monotonic() - self._memory_record_started) if self._memory_record_started is not None else None
        self._memory_record_started = None
        self._log("Memory record", f"Assistant response recorded{f' in {elapsed:.3f}s' if elapsed is not None else ''}")
        if not self._closing:
            self._set_input_enabled(True)

    def _on_memory_session_started(self):
        self._log("Memory", "New session started")
        if not self._closing:
            self._set_input_enabled(True)

    def _on_memory_failed(self, operation: str, message: str):
        self._memory_prepare_started = None
        self._memory_record_started = None
        self._log("Memory error", f"{operation}: {message}")
        if not self._closing:
            QMessageBox.warning(self, "Memory Error", f"{operation}: {message}")
        if operation == "open":
            self._pending_memory_kind = "off"
            self._memory_actions["off"].setChecked(True)
        elif operation != "close" and not self._closing:
            self._set_input_enabled(True)

    def _on_memory_stopped(self):
        self._log("Memory", "Backend stopped")
        old = self.backend
        self.backend = None
        if old is not None:
            old.deleteLater()
        if self._closing:
            self._begin_shutdown()
        elif self._pending_memory_kind is not None:
            self._activate_backend(self._pending_memory_kind)

    def _on_gemma_answered(self, result):
        reply = result["reply"]
        self.text_area.append(f"Gemma> {reply}")
        self._log("Gemma", reply)
        self._log("Gemma report", result.get("report", ""))
        if not self._closing:
            self._set_input_enabled(True)

    def _on_gemma_stopped(self):
        old = self.gemma
        self.gemma = None
        if old is not None:
            old.deleteLater()
        if self._closing:
            self._begin_shutdown()
        elif self._pending_memory_kind is not None:
            self._activate_backend(self._pending_memory_kind)

    def open_memory_settings(self):
        dialog = MemorySettingsDialog(*self._mini_settings(), parent=self)
        if dialog.exec():
            repo, db = dialog.values()
            self.settings.setValue("mini_gemma/repo", repo)
            self.settings.setValue("mini_gemma/db", db)
            if self._memory_actions["mini"].isChecked() and self.backend is not None:
                self._set_backend("mini")

    def open_full_gemma_settings(self):
        dialog = FullGemmaSettingsDialog(
            self.settings.value("full_gemma/command", "", type=str),
            self.settings.value("full_gemma/cwd", "", type=str),
            self.settings.value("full_gemma/timeout", 180, type=int),
            self,
        )
        if dialog.exec():
            command, cwd, timeout = dialog.values()
            if not command:
                QMessageBox.warning(self, "Full Gemma", "Enter the Java runner command.")
                return
            self.settings.setValue("full_gemma/command", command)
            self.settings.setValue("full_gemma/cwd", cwd)
            self.settings.setValue("full_gemma/timeout", timeout)
            if self._memory_actions["full"].isChecked() and self.gemma is not None:
                self._set_backend("full")

    def new_session(self):
        self._log("Session", "New session requested")
        if self.backend is not None:
            self.backend.new_session()
            self._set_input_enabled(False)
            self.stop_button.setEnabled(False)
        if self.gemma is not None:
            self.gemma.new_session()
            self._set_input_enabled(False)
            self.stop_button.setEnabled(False)
        self.messages.clear()
        self.text_area.append("\n[New session — memory kept]" if self.backend or self.gemma else "\n[New session]")

    def refresh_api_menu(self):
        self.api_menu.clear()
        for act in self.api_group.actions():
            self.api_group.removeAction(act)
        self._api_actions = {}

        reload_action = QAction("Reload models.json / .env", self)
        reload_action.triggered.connect(self.refresh_api_menu)
        self.api_menu.addAction(reload_action)
        self.api_menu.addSeparator()
        self._add_api_action("", "None (local server)")

        try:
            entries = load_entries()
        except Exception as exc:
            err = QAction(f"(Failed to load models.json: {exc})", self)
            err.setEnabled(False)
            self.api_menu.addAction(err)
            self._sync_api_check()
            return
        for name, entry in entries.items():
            act = self._add_api_action(name, name)
            provider = entry.get("provider")
            if provider not in SUPPORTED:
                act.setText(f"{name} ({provider}: not supported yet)")
                act.setEnabled(False)
        self._sync_api_check()

    def _add_api_action(self, name: str, text: str) -> QAction:
        act = QAction(text, self)
        act.setCheckable(True)
        act.triggered.connect(lambda checked=False, n=name: self._select_api(n))
        self.api_group.addAction(act)
        self.api_menu.addAction(act)
        self._api_actions[name] = act
        return act

    def _sync_api_check(self):
        name = self.api_model.name if self.api_model else ""
        (self._api_actions.get(name) or self._api_actions[""]).setChecked(True)

    def _sync_local_checks(self):
        self.model_action_group.setExclusive(False)
        for act in self.model_action_group.actions():
            act.setChecked(self.api_model is None and act.text() == self.current_model)
        self.model_action_group.setExclusive(True)

    def _select_api(self, name: str):
        if name == "":
            if self.api_model is None:
                return
            self.api_model = None
            note = "[Using the local server — history cleared]"
        else:
            try:
                api = build(name, load_entries()[name])
            except Exception as exc:
                QMessageBox.warning(self, "API Model Error", f"Could not use '{name}':\n{exc}")
                self._sync_api_check()
                return
            self.api_model = api
            note = f"[Switched to API model {api.label} ({api.host}) — history cleared]"
            if self.backend is not None:
                note += f"\n[memory evidence will be sent to {api.host}]"
        self._sync_local_checks()
        self.messages.clear()
        if self.backend is not None:
            self.backend.new_session()
            self._set_input_enabled(False)
            self.stop_button.setEnabled(False)
        if self.gemma is not None:
            self.gemma.set_model(self.config, self.current_model, self.api_model)
            self._set_input_enabled(False)
            self.stop_button.setEnabled(False)
        self.text_area.append("\n" + note)





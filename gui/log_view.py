from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QMainWindow, QTextEdit


class LogView(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowFlag(Qt.Window)
        self.setWindowTitle("ChatLoco Log")
        self.resize(640, 500)
        self.text_area = QTextEdit()
        self.text_area.setPlaceholderText("Conversation and memory diagnostics will appear here.")
        self.text_area.setReadOnly(True)
        self.setCentralWidget(self.text_area)

    def append_entry(self, label: str, text: str) -> None:
        """Keep the original text as plain text, even when it contains markup."""
        cursor = self.text_area.textCursor()
        cursor.movePosition(QTextCursor.End)
        if not self.text_area.document().isEmpty():
            cursor.insertText("\n\n")
        cursor.insertText(f"[{datetime.now().astimezone().isoformat(timespec='seconds')}] {label}\n")
        cursor.insertText(text)
        self.text_area.setTextCursor(cursor)
        self.text_area.ensureCursorVisible()

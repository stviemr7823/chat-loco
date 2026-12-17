from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QTextEdit, QMainWindow


class LogView(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Log View")
        self.resize(400, 500)
        self.text_area = QTextEdit()
        self.text_area.setPlaceholderText("Multi-line text area...")
        self.text_area.setReadOnly(True)
        self.setCentralWidget(self.text_area)

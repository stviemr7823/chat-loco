
import sys
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction

from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMainWindow,
    QSplitter,
    QTextEdit, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QToolBar,
)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("ChatLoco")
        self.resize(640, 480)

        central_widget = QWidget()
        main_layout = QVBoxLayout(central_widget)


        self.text_area = QTextEdit()
        self.text_area.setPlaceholderText("Multi-line text area...")
        self.text_area.setReadOnly(True)
        self.text_field = QLineEdit()
        self.text_field.setPlaceholderText("Single-line text field...")
        self.button = QPushButton("Send")

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(self.text_field)
        bottom_row.addWidget(self.button)

        main_layout.addWidget(self.text_area)
        main_layout.addLayout(bottom_row)

        self.setCentralWidget(central_widget)

        toolbar = QToolBar("Main Toolbar")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        button_action = QAction("File", self)
        button_action.setStatusTip("File menu")
        button_action.triggered.connect(self.toolbar_button_clicked)

        button_action2 = QAction("Options", self)
        button_action2.setStatusTip("Options menu")
        button_action2.triggered.connect(self.toolbar_button_clicked)
        toolbar.addAction(button_action2)

        toolbar.addAction(button_action)
        toolbar.addAction(button_action2)

    def toolbar_button_clicked(self, s):
        print("click", s)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

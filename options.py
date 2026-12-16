from cProfile import label
from dataclasses import dataclass
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QSpinBox, QCheckBox, QLineEdit
)


@dataclass
class ChatConfig:
    temperature: float = 0.7
    max_tokens: int = 1024
    thinking: bool | None = None  # None = default, True = On, False = Off
    show_thinking: bool = False   # display reasoning_content as it streams
    timeout: int = 120


class OptionsDialog(QDialog):
    def __init__(self, config: ChatConfig, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Chat Options")

        self.temp_spin = QDoubleSpinBox()
        self.temp_spin.setRange(0.0, 2.0)
        self.temp_spin.setSingleStep(0.05)
        self.temp_spin.setValue(config.temperature)

        self.tokens_spin = QSpinBox()
        self.tokens_spin.setRange(1, 131072)
        self.tokens_spin.setValue(config.max_tokens)

        self.timeout_spin = QSpinBox()
        self.timeout_spin.setRange(0, 3600)
        self.timeout_spin.setSuffix(" s")
        self.timeout_spin.setSpecialValueText("No limit")  # shown when value is 0
        self.timeout_spin.setValue(config.timeout)

        self.thinking_combo = QComboBox()
        self.thinking_combo.addItem("Default", None)
        self.thinking_combo.addItem("On", True)
        self.thinking_combo.addItem("Off", False)
        idx = self.thinking_combo.findData(config.thinking)
        if idx >= 0:
            self.thinking_combo.setCurrentIndex(idx)

        self.show_thinking_check = QCheckBox()
        self.show_thinking_check.setChecked(config.show_thinking)


        form = QFormLayout(self)
        form.addRow("Temperature:", self.temp_spin)
        form.addRow("Max tokens:", self.tokens_spin)
        form.addRow("Timeout:", self.timeout_spin)
        form.addRow("Thinking:", self.thinking_combo)
        form.addRow("Show thinking:", self.show_thinking_check)


        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def get_config(self) -> ChatConfig:
        return ChatConfig(
            temperature=self.temp_spin.value(),
            max_tokens=self.tokens_spin.value(),
            thinking=self.thinking_combo.currentData(),
            show_thinking=self.show_thinking_check.isChecked(),
            timeout=self.timeout_spin.value(),
        )

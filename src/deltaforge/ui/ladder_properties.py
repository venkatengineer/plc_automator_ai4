"""Properties panel for editing selected Ladder networks and elements."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from deltaforge.models.ir import (
    CoilIR,
    ContactIR,
    CounterIR,
    InstructionIR,
    LadderElementIR,
    NetworkIR,
    TimerIR,
)
from deltaforge.ui.ladder_controller import ElementPath


class LadderPropertiesPanel(QWidget):
    """Inspector/editor for the currently selected graphical Ladder item."""

    apply_requested = Signal(tuple, dict)  # ElementPath, updates dict

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._current_path: ElementPath | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)

        self._box = QGroupBox("Ladder Element Properties")
        self._form = QFormLayout(self._box)

        self._kind_label = QLabel("No selection")
        self._form.addRow("Item:", self._kind_label)

        self._type_combo = QComboBox()
        self._form.addRow("Type:", self._type_combo)

        self._operand_edit = QLineEdit()
        self._form.addRow("Operand / Device:", self._operand_edit)

        self._preset_edit = QLineEdit()
        self._form.addRow("Preset / Operands:", self._preset_edit)

        self._reset_edit = QLineEdit()
        self._form.addRow("Reset Operand:", self._reset_edit)

        self._hw_note = QLabel("")
        self._hw_note.setWordWrap(True)
        self._hw_note.setStyleSheet("color: #92400e; font-size: 8.5pt;")

        btn_row = QHBoxLayout()
        self._apply_btn = QPushButton("Apply Changes")
        self._apply_btn.clicked.connect(self._emit_apply)
        btn_row.addStretch(1)
        btn_row.addWidget(self._apply_btn)

        root.addWidget(self._box)
        root.addWidget(self._hw_note)
        root.addLayout(btn_row)
        root.addStretch(1)

        self.set_target(None, None)

    def set_target(
        self, path: ElementPath | None, item: NetworkIR | LadderElementIR | None
    ) -> None:
        """Populate editable fields for the selected NetworkIR or LadderElementIR."""
        self._current_path = path
        self._type_combo.clear()
        self._operand_edit.clear()
        self._preset_edit.clear()
        self._reset_edit.clear()
        self._hw_note.clear()

        # Hide optional fields by default
        self._set_row_visible(self._type_combo, False)
        self._set_row_visible(self._operand_edit, False)
        self._set_row_visible(self._preset_edit, False)
        self._set_row_visible(self._reset_edit, False)
        self._apply_btn.setEnabled(False)

        if path is None or item is None:
            self._kind_label.setText("No element selected")
            return

        self._apply_btn.setEnabled(True)

        if isinstance(item, NetworkIR):
            self._kind_label.setText(f"Network {item.index}")
            self._set_row_visible(self._operand_edit, True, "Label:")
            self._operand_edit.setText(item.label)
            return

        if isinstance(item, ContactIR):
            self._kind_label.setText("Contact")
            self._type_combo.addItems(["no", "nc"])
            self._type_combo.setCurrentText(item.kind.value)
            self._set_row_visible(self._type_combo, True, "Contact Type:")
            self._set_row_visible(self._operand_edit, True, "Operand / Symbol:")
            self._operand_edit.setText(item.operand)
            self._hw_note.setText(
                "Note: Physical device addresses remain unverified until Milestone 5 CPU profiles."
            )
            return

        if isinstance(item, CoilIR):
            self._kind_label.setText("Coil")
            self._type_combo.addItems(["out", "set", "reset"])
            self._type_combo.setCurrentText(item.kind.value)
            self._set_row_visible(self._type_combo, True, "Coil Type:")
            self._set_row_visible(self._operand_edit, True, "Operand / Symbol:")
            self._operand_edit.setText(item.operand)
            self._hw_note.setText(
                "Note: Physical device addresses remain unverified until Milestone 5 CPU profiles."
            )
            return

        if isinstance(item, TimerIR):
            self._kind_label.setText("Timer")
            self._type_combo.addItems(["TON", "TOF"])
            self._type_combo.setCurrentText(item.timer_type.upper())
            self._set_row_visible(self._type_combo, True, "Instruction:")
            self._set_row_visible(self._operand_edit, True, "Timer Device:")
            self._operand_edit.setText(item.device)
            self._set_row_visible(self._preset_edit, True, "Preset:")
            self._preset_edit.setText(str(item.preset))
            self._hw_note.setText(
                "Unverified: Timer range and timebase depend on target Delta CPU documentation."
            )
            return

        if isinstance(item, CounterIR):
            self._kind_label.setText("Counter")
            self._type_combo.addItems(["CTU", "CTD"])
            self._type_combo.setCurrentText(item.counter_type.upper())
            self._set_row_visible(self._type_combo, True, "Instruction:")
            self._set_row_visible(self._operand_edit, True, "Counter Device:")
            self._operand_edit.setText(item.device)
            self._set_row_visible(self._preset_edit, True, "Preset:")
            self._preset_edit.setText(str(item.preset))
            self._set_row_visible(self._reset_edit, True, "Reset Operand:")
            self._reset_edit.setText(item.reset_operand or "")
            self._hw_note.setText(
                "Unverified: Counter capacity and reset behavior depend on target Delta CPU documentation."
            )
            return

        if isinstance(item, InstructionIR):
            self._kind_label.setText("Instruction Placeholder")
            self._set_row_visible(self._operand_edit, True, "Mnemonic:")
            self._operand_edit.setText(item.mnemonic)
            self._set_row_visible(self._preset_edit, True, "Operands:")
            self._preset_edit.setText(" ".join(item.operands))
            self._hw_note.setText(
                "Unverified: Instruction availability depends on target Delta CPU documentation."
            )
            return

        self._kind_label.setText(type(item).__name__)
        self._apply_btn.setEnabled(False)

    def _set_row_visible(
        self, field: QWidget, visible: bool, label_text: str | None = None
    ) -> None:
        label = self._form.labelForField(field)
        if label is not None:
            if label_text is not None and hasattr(label, "setText"):
                label.setText(label_text)  # type: ignore[union-attr]
            label.setVisible(visible)
        field.setVisible(visible)

    def current_updates(self) -> dict[str, Any]:
        """Build property update dictionary from current form inputs."""
        kind_text = self._kind_label.text()
        if kind_text.startswith("Network"):
            return {"label": self._operand_edit.text()}
        if kind_text == "Contact":
            return {
                "kind": self._type_combo.currentText(),
                "operand": self._operand_edit.text(),
            }
        if kind_text == "Coil":
            return {
                "kind": self._type_combo.currentText(),
                "operand": self._operand_edit.text(),
            }
        if kind_text == "Timer":
            return {
                "timer_type": self._type_combo.currentText(),
                "device": self._operand_edit.text(),
                "preset": self._preset_edit.text(),
            }
        if kind_text == "Counter":
            return {
                "counter_type": self._type_combo.currentText(),
                "device": self._operand_edit.text(),
                "preset": self._preset_edit.text(),
                "reset_operand": self._reset_edit.text(),
            }
        if kind_text == "Instruction Placeholder":
            return {
                "mnemonic": self._operand_edit.text(),
                "operands": self._preset_edit.text(),
            }
        return {}

    def _emit_apply(self) -> None:
        if self._current_path is None:
            return
        self.apply_requested.emit(self._current_path, self.current_updates())

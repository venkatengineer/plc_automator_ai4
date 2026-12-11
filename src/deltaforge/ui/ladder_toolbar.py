"""Toolbar for graphical Ladder Logic editing actions."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QUndoStack
from PySide6.QtWidgets import QToolBar, QWidget


class LadderToolbar(QToolBar):
    """Provides graphical Ladder drafting, move, delete, and undo/redo actions."""

    add_network_requested = Signal()
    delete_network_requested = Signal()
    add_contact_requested = Signal()
    insert_series_contact_requested = Signal()
    add_branch_requested = Signal()
    add_coil_requested = Signal()
    add_timer_requested = Signal()
    add_counter_requested = Signal()
    add_instruction_requested = Signal()
    move_left_requested = Signal()
    move_right_requested = Signal()
    delete_element_requested = Signal()

    def __init__(self, undo_stack: QUndoStack, parent: QWidget | None = None) -> None:
        super().__init__("Ladder Tools", parent)
        self.setMovable(False)

        self.act_add_network = self._make_action("+ Network", self.add_network_requested)
        self.act_del_network = self._make_action("- Network", self.delete_network_requested)
        self.addSeparator()
        self.act_add_contact = self._make_action("+ Contact", self.add_contact_requested)
        self.act_insert_series = self._make_action(
            "+ Series Contact", self.insert_series_contact_requested
        )
        self.act_add_branch = self._make_action("+ Branch", self.add_branch_requested)
        self.act_add_coil = self._make_action("+ Coil", self.add_coil_requested)
        self.act_add_timer = self._make_action("+ Timer", self.add_timer_requested)
        self.act_add_counter = self._make_action("+ Counter", self.add_counter_requested)
        self.act_add_instr = self._make_action("+ Instr", self.add_instruction_requested)
        self.addSeparator()
        self.act_move_left = self._make_action("Move Left", self.move_left_requested)
        self.act_move_right = self._make_action("Move Right", self.move_right_requested)
        self.act_delete = self._make_action("Delete", self.delete_element_requested)
        self.addSeparator()

        self.act_undo = undo_stack.createUndoAction(self, "Undo")
        self.act_redo = undo_stack.createRedoAction(self, "Redo")
        self.addAction(self.act_undo)
        self.addAction(self.act_redo)

    def _make_action(self, label: str, sig: Signal) -> QAction:
        act = QAction(label, self)
        act.triggered.connect(sig.emit)
        self.addAction(act)
        return act

    def update_selection_state(
        self, *, has_networks: bool, is_network: bool, is_element: bool
    ) -> None:
        self.act_del_network.setEnabled(is_network or is_element)
        self.act_add_contact.setEnabled(has_networks)
        self.act_insert_series.setEnabled(is_element)
        self.act_add_branch.setEnabled(has_networks)
        self.act_add_coil.setEnabled(has_networks)
        self.act_add_timer.setEnabled(has_networks)
        self.act_add_counter.setEnabled(has_networks)
        self.act_add_instr.setEnabled(has_networks)
        self.act_move_left.setEnabled(is_element)
        self.act_move_right.setEnabled(is_element)
        self.act_delete.setEnabled(is_element)

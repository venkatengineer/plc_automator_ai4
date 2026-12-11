"""Bidirectional Text Ladder DSL + Graphical Ladder Editor workspace."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from deltaforge.ladder.lowering import LadderToIRLowerer
from deltaforge.ladder.parser import LadderParser
from deltaforge.ladder.serializer import LadderSerializer
from deltaforge.models.ir import ProgramIR, SourceLanguage
from deltaforge.ui.code_editor import CodeEditor
from deltaforge.ui.ladder_canvas import LadderCanvasView
from deltaforge.ui.ladder_controller import (
    ElementPath,
    LadderEditController,
    LadderEditError,
)
from deltaforge.ui.ladder_properties import LadderPropertiesPanel
from deltaforge.ui.ladder_toolbar import LadderToolbar


class LadderProgramWorkspace(QWidget):
    """Combined Text Ladder DSL and Graphical Ladder Logic editor for a .ldsl file."""

    mode_changed = Signal(str)  # "text" | "graphical"

    def __init__(
        self,
        file_path: Path,
        initial_text: str,
        *,
        project_variables: Sequence[str] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.file_path = file_path
        self._parser = LadderParser()
        self._lowerer = LadderToIRLowerer()
        self._serializer = LadderSerializer()
        self._syncing = False
        self._has_text_errors = False

        self._controller = LadderEditController(self)
        self._controller.ir_changed.connect(self._on_controller_ir_changed)

        # Top mode switcher bar
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(6, 4, 6, 4)

        self._btn_text = QPushButton("Text Ladder DSL")
        self._btn_text.setCheckable(True)
        self._btn_text.setChecked(True)

        self._btn_graph = QPushButton("Graphical Ladder Editor")
        self._btn_graph.setCheckable(True)

        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._mode_group.addButton(self._btn_text, 0)
        self._mode_group.addButton(self._btn_graph, 1)

        self._btn_text.clicked.connect(self.switch_to_text)
        self._btn_graph.clicked.connect(lambda: self.switch_to_graphical(interactive=True))

        self._sync_status = QLabel("Synced")
        self._sync_status.setStyleSheet("color: #0f766e; font-size: 8.5pt;")

        top_bar.addWidget(self._btn_text)
        top_bar.addWidget(self._btn_graph)
        top_bar.addStretch(1)
        top_bar.addWidget(self._sync_status)

        # Page 0: Text Ladder DSL CodeEditor
        self._code_editor = CodeEditor(file_path=file_path)
        self._code_editor.set_project_variables(project_variables)
        self._code_editor.setPlainText(initial_text)
        self._code_editor.document().setModified(False)
        self._code_editor.diagnostics_updated.connect(self._on_text_diagnostics_updated)

        # Page 1: Graphical Ladder Editor
        graph_page = QWidget()
        graph_layout = QVBoxLayout(graph_page)
        graph_layout.setContentsMargins(0, 0, 0, 0)

        self._toolbar = LadderToolbar(self._controller.undo_stack)
        self._canvas = LadderCanvasView()
        self._properties = LadderPropertiesPanel()

        self._canvas.selection_changed.connect(self._on_canvas_selection_changed)
        self._properties.apply_requested.connect(self._on_properties_apply)
        self._connect_toolbar()

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._canvas)
        splitter.addWidget(self._properties)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)

        graph_layout.addWidget(self._toolbar)
        graph_layout.addWidget(splitter, 1)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._code_editor)
        self._stack.addWidget(graph_page)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(top_bar)
        layout.addWidget(self._stack, 1)

        # Initial parse into IR + graphical scene
        self._code_editor.refresh_diagnostics()
        self.sync_from_text(clear_undo=True)

    @property
    def code_editor(self) -> CodeEditor:
        return self._code_editor

    @property
    def controller(self) -> LadderEditController:
        return self._controller

    @property
    def canvas(self) -> LadderCanvasView:
        return self._canvas

    @property
    def toolbar(self) -> LadderToolbar:
        return self._toolbar

    @property
    def properties_panel(self) -> LadderPropertiesPanel:
        return self._properties

    @property
    def current_mode(self) -> str:
        return "graphical" if self._stack.currentIndex() == 1 else "text"

    @property
    def has_text_errors(self) -> bool:
        return self._has_text_errors

    def _connect_toolbar(self) -> None:
        self._toolbar.add_network_requested.connect(self._on_add_network)
        self._toolbar.delete_network_requested.connect(self._on_delete_network)
        self._toolbar.add_contact_requested.connect(
            lambda: self._run_edit(
                lambda: self._controller.add_contact(self._canvas.selected_path)
            )
        )
        self._toolbar.insert_series_contact_requested.connect(
            lambda: self._run_edit(
                lambda: self._controller.add_contact(
                    self._canvas.selected_path,
                    operand="SeriesContact",
                    after=True,
                )
            )
        )
        self._toolbar.add_branch_requested.connect(
            lambda: self._run_edit(
                lambda: self._controller.create_parallel_branch(
                    self._canvas.selected_path
                )
            )
        )
        self._toolbar.add_coil_requested.connect(
            lambda: self._run_edit(
                lambda: self._controller.add_coil(self._canvas.selected_path)
            )
        )
        self._toolbar.add_timer_requested.connect(
            lambda: self._run_edit(
                lambda: self._controller.add_timer(self._canvas.selected_path)
            )
        )
        self._toolbar.add_counter_requested.connect(
            lambda: self._run_edit(
                lambda: self._controller.add_counter(self._canvas.selected_path)
            )
        )
        self._toolbar.add_instruction_requested.connect(
            lambda: self._run_edit(
                lambda: self._controller.add_instruction(self._canvas.selected_path)
            )
        )
        self._toolbar.move_left_requested.connect(lambda: self._on_move(-1))
        self._toolbar.move_right_requested.connect(lambda: self._on_move(1))
        self._toolbar.delete_element_requested.connect(self._on_delete_element)

    def switch_to_text(self) -> None:
        self._btn_text.setChecked(True)
        self._stack.setCurrentIndex(0)
        self._code_editor.setFocus()
        self.mode_changed.emit("text")

    def switch_to_graphical(self, *, interactive: bool = True) -> bool:
        self.sync_from_text(clear_undo=False)
        if self._has_text_errors:
            if interactive:
                choice = QMessageBox.question(
                    self,
                    "Ladder DSL Syntax Errors",
                    "The Ladder DSL text contains syntax or topology errors.\n\n"
                    "Discard invalid text edits and restore the last valid graphical "
                    "program, or return to the Text editor to fix them?",
                    QMessageBox.StandardButton.Discard
                    | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                if choice == QMessageBox.StandardButton.Cancel:
                    self._btn_text.setChecked(True)
                    self._stack.setCurrentIndex(0)
                    return False
                # Discard invalid text edits -> restore text from last valid IR
                self._sync_text_from_ir(
                    self._controller.program_ir, mark_modified=True
                )
                self._has_text_errors = False
            else:
                # Non-interactive: keep invalid text intact, lock graphical edits
                self._toolbar.setEnabled(False)
                self._properties.setEnabled(False)
                self._btn_graph.setChecked(True)
                self._stack.setCurrentIndex(1)
                self.mode_changed.emit("graphical")
                return True

        self._toolbar.setEnabled(True)
        self._properties.setEnabled(True)
        self._btn_graph.setChecked(True)
        self._stack.setCurrentIndex(1)
        self.mode_changed.emit("graphical")
        return True

    def sync_from_text(self, *, clear_undo: bool = False) -> bool:
        """Parse CodeEditor text and update graphical IR when valid."""
        if self._syncing:
            return not self._has_text_errors

        text = self._code_editor.toPlainText()
        res = self._parser.parse(text, file_path=self.file_path.name)
        if res.success and res.program is not None:
            ir = self._lowerer.lower_program(
                res.program,
                source_path=self.file_path.name,
            )
            self._has_text_errors = False
            self._sync_status.setText("Synced")
            self._sync_status.setStyleSheet("color: #0f766e; font-size: 8.5pt;")
            self._toolbar.setEnabled(True)
            self._properties.setEnabled(True)
            self._syncing = True
            try:
                self._controller.set_program_ir(ir, clear_undo=clear_undo)
                self._canvas.render_program(ir)
                self._refresh_selection_ui(self._canvas.selected_path)
            finally:
                self._syncing = False
            return True

        # Preserve last valid graphical representation!
        self._has_text_errors = True
        self._sync_status.setText(
            "DSL errors — graphical view retains last valid program"
        )
        self._sync_status.setStyleSheet("color: #b91c1c; font-size: 8.5pt;")
        if self._controller.program_ir.name == "MainLadder" and not self._controller.program_ir.networks:
            fallback = ProgramIR(
                name=self.file_path.stem or "MainLadder",
                source_language=SourceLanguage.LADDER_DSL,
                source_path=self.file_path.name,
            )
            self._syncing = True
            try:
                self._controller.set_program_ir(fallback, clear_undo=True)
                self._canvas.render_program(fallback)
            finally:
                self._syncing = False
        return False

    def _on_text_diagnostics_updated(self, _diagnostics: list) -> None:
        if not self._syncing:
            self.sync_from_text(clear_undo=False)

    def _on_controller_ir_changed(self, program_ir: ProgramIR) -> None:
        if self._syncing:
            return
        self._syncing = True
        try:
            self._canvas.render_program(program_ir)
            self._refresh_selection_ui(self._canvas.selected_path)
            self._sync_text_from_ir(program_ir, mark_modified=True)
            self._has_text_errors = False
            self._sync_status.setText("Synced")
            self._sync_status.setStyleSheet("color: #0f766e; font-size: 8.5pt;")
        finally:
            self._syncing = False

    def _sync_text_from_ir(
        self, program_ir: ProgramIR, *, mark_modified: bool
    ) -> None:
        dsl_text = self._serializer.serialize_program(program_ir)
        if dsl_text == self._code_editor.toPlainText():
            return
        was_blocked = self._code_editor.blockSignals(True)
        try:
            cursor = self._code_editor.textCursor()
            cursor.beginEditBlock()
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.insertText(dsl_text)
            cursor.endEditBlock()
            self._code_editor.document().setModified(mark_modified)
        finally:
            self._code_editor.blockSignals(was_blocked)
        self._code_editor.refresh_diagnostics()
        self._code_editor.modificationChanged.emit(
            self._code_editor.document().isModified()
        )

    def _on_canvas_selection_changed(self, path: ElementPath | None) -> None:
        self._refresh_selection_ui(path)

    def _refresh_selection_ui(self, path: ElementPath | None) -> None:
        item = self._controller.get_element(path) if path is not None else None
        self._properties.set_target(path, item)
        is_net = path is not None and len(path) == 1
        is_elem = path is not None and len(path) >= 2
        self._toolbar.update_selection_state(
            has_networks=bool(self._controller.program_ir.networks),
            is_network=is_net,
            is_element=is_elem,
        )

    def _run_edit(self, fn) -> None:
        try:
            fn()
        except LadderEditError as exc:
            QMessageBox.warning(self, "Invalid Ladder Operation", str(exc))

    def _on_add_network(self) -> None:
        def _do() -> None:
            new_pos = self._controller.add_network()
            self._canvas.select_path((new_pos,))

        self._run_edit(_do)

    def _on_delete_network(self) -> None:
        path = self._canvas.selected_path
        if path is None:
            return
        self._run_edit(lambda: self._controller.delete_network(path[0]))

    def _on_delete_element(self) -> None:
        path = self._canvas.selected_path
        if path is None:
            return
        self._run_edit(lambda: self._controller.delete_element(path))

    def _on_move(self, delta: int) -> None:
        path = self._canvas.selected_path
        if path is None:
            return

        def _do() -> None:
            new_path = self._controller.move_element(path, delta)
            self._canvas.select_path(new_path)

        self._run_edit(_do)

    def _on_properties_apply(
        self, path: ElementPath, updates: dict[str, Any]
    ) -> None:
        self._run_edit(
            lambda: self._controller.update_element_properties(path, updates)
        )

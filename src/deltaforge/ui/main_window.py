"""Main window for the DeltaForge desktop IDE."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMessageBox,
    QMainWindow,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from deltaforge import __version__
from deltaforge.export.exporter import SourceExporter
from deltaforge.models.project import utc_now_iso
from deltaforge.project.manager import (
    LoadedProject,
    ProjectError,
    ProjectManager,
)
from deltaforge.ui.code_editor import CodeEditor
from deltaforge.ui.device_browser import PropertiesDeviceBrowser
from deltaforge.ui.diagnostics_panel import DiagnosticsPanel
from deltaforge.ui.dialogs import (
    HardwareTargetDialog,
    NewProgramDialog,
    NewProjectDialog,
)
from deltaforge.ui.explorer import ProjectExplorerWidget
from deltaforge.ui.ladder_editor import LadderProgramWorkspace
from deltaforge.ui.theme import INDUSTRIAL_QSS
from deltaforge.validation.engine import ValidationEngine


class DeltaForgeMainWindow(QMainWindow):
    """Primary desktop IDE window for DeltaForge."""

    def __init__(self, initial_project: Path | str | None = None) -> None:
        super().__init__()
        self._manager = ProjectManager()
        self._validator = ValidationEngine(manager=self._manager)
        self._exporter = SourceExporter(
            manager=self._manager, validator=self._validator
        )
        self._loaded: LoadedProject | None = None

        self.setWindowTitle(f"DeltaForge IDE v{__version__} — Delta PLC Engineering")
        self.resize(1360, 860)

        self._tabs = QTabWidget()
        self._tabs.setTabsClosable(True)
        self._tabs.setDocumentMode(True)
        self._tabs.tabCloseRequested.connect(self._close_tab)
        self._tabs.currentChanged.connect(self._on_tab_changed)

        self._welcome_widget = self._build_welcome_widget()
        self._center_container = QWidget()
        center_layout = QVBoxLayout(self._center_container)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.addWidget(self._welcome_widget)
        center_layout.addWidget(self._tabs)
        self._tabs.hide()
        self.setCentralWidget(self._center_container)

        # Docks
        self._explorer = ProjectExplorerWidget()
        self._explorer.file_activated.connect(self.open_file)
        self._explorer.new_program_requested.connect(self.new_program)
        self._explorer.refresh_requested.connect(self.refresh_project)

        self._explorer_dock = QDockWidget("Project Explorer", self)
        self._explorer_dock.setWidget(self._explorer)
        self._explorer_dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._explorer_dock)

        self._device_browser = PropertiesDeviceBrowser()
        self._device_browser.change_target_requested.connect(self.configure_target)

        self._device_dock = QDockWidget("Properties & Device Browser", self)
        self._device_dock.setWidget(self._device_browser)
        self._device_dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._device_dock)

        self._diagnostics = DiagnosticsPanel()
        self._diagnostics.diagnostic_activated.connect(self._open_diagnostic_location)

        self._diagnostics_dock = QDockWidget("Diagnostics & Build Output", self)
        self._diagnostics_dock.setWidget(self._diagnostics)
        self._diagnostics_dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea)
        self.addDockWidget(
            Qt.DockWidgetArea.BottomDockWidgetArea, self._diagnostics_dock
        )

        # Status Bar
        self._status_target = QLabel("Target: No project")
        self._status_cursor = QLabel("Ln 1, Col 1")
        self._status_safety = QLabel("Engineering review required before PLC deployment")
        self.statusBar().addWidget(self._status_target)
        self.statusBar().addPermanentWidget(self._status_safety)
        self.statusBar().addPermanentWidget(self._status_cursor)

        self._create_actions_and_chrome()
        self._update_action_states()

        if initial_project is not None:
            self.open_project(Path(initial_project))

    @staticmethod
    def _build_welcome_widget() -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title = QLabel("DeltaForge — Delta PLC Engineering IDE")
        title.setStyleSheet("font-size: 16pt; font-weight: 600; color: #1e293b;")
        subtitle = QLabel(
            "Use File -> New Project or File -> Open Project to begin.\n"
            "AI coding agents can inspect and validate projects via the 'deltaforge' CLI."
        )
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #475569; margin-top: 8px;")
        layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle, alignment=Qt.AlignmentFlag.AlignCenter)
        return panel

    def _create_actions_and_chrome(self) -> None:
        self._act_new_project = QAction("New Project", self)
        self._act_new_project.setShortcut(QKeySequence("Ctrl+Shift+N"))
        self._act_new_project.triggered.connect(self.new_project)

        self._act_open_project = QAction("Open Project", self)
        self._act_open_project.setShortcut(QKeySequence.StandardKey.Open)
        self._act_open_project.triggered.connect(self.open_project_dialog)

        self._act_new_program = QAction("New Program", self)
        self._act_new_program.setShortcut(QKeySequence.StandardKey.New)
        self._act_new_program.triggered.connect(self.new_program)

        self._act_save = QAction("Save", self)
        self._act_save.setShortcut(QKeySequence.StandardKey.Save)
        self._act_save.triggered.connect(self.save_current_tab)

        self._act_save_all = QAction("Save All", self)
        self._act_save_all.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self._act_save_all.triggered.connect(self.save_all_tabs)

        self._act_validate = QAction("Validate", self)
        self._act_validate.setShortcut(QKeySequence("F5"))
        self._act_validate.triggered.connect(self.validate_project)

        self._act_build = QAction("Build IR", self)
        self._act_build.setShortcut(QKeySequence("F7"))
        self._act_build.triggered.connect(self.build_project)

        self._act_export = QAction("Export Source", self)
        self._act_export.triggered.connect(self.export_source)

        self._act_target = QAction("Hardware Target...", self)
        self._act_target.triggered.connect(self.configure_target)

        self._act_exit = QAction("Exit", self)
        self._act_exit.setShortcut(QKeySequence.StandardKey.Quit)
        self._act_exit.triggered.connect(self.close)

        # Menu Bar
        file_menu = self.menuBar().addMenu("&File")
        file_menu.addAction(self._act_new_project)
        file_menu.addAction(self._act_open_project)
        file_menu.addAction(self._act_new_program)
        file_menu.addSeparator()
        file_menu.addAction(self._act_save)
        file_menu.addAction(self._act_save_all)
        file_menu.addSeparator()
        file_menu.addAction(self._act_exit)

        proj_menu = self.menuBar().addMenu("&Project")
        proj_menu.addAction(self._act_validate)
        proj_menu.addAction(self._act_build)
        proj_menu.addAction(self._act_export)
        proj_menu.addSeparator()
        proj_menu.addAction(self._act_target)

        view_menu = self.menuBar().addMenu("&View")
        view_menu.addAction(self._explorer_dock.toggleViewAction())
        view_menu.addAction(self._device_dock.toggleViewAction())
        view_menu.addAction(self._diagnostics_dock.toggleViewAction())

        # Main Toolbar
        toolbar = QToolBar("Main Toolbar", self)
        toolbar.setMovable(False)
        toolbar.addAction(self._act_new_project)
        toolbar.addAction(self._act_open_project)
        toolbar.addAction(self._act_new_program)
        toolbar.addSeparator()
        toolbar.addAction(self._act_save)
        toolbar.addAction(self._act_save_all)
        toolbar.addSeparator()
        toolbar.addAction(self._act_validate)
        toolbar.addAction(self._act_build)
        toolbar.addAction(self._act_export)
        self.addToolBar(toolbar)

    def _update_action_states(self) -> None:
        has_project = self._loaded is not None
        has_editor = self.current_editor() is not None
        self._act_new_program.setEnabled(has_project)
        self._act_validate.setEnabled(has_project)
        self._act_build.setEnabled(has_project)
        self._act_export.setEnabled(has_project)
        self._act_target.setEnabled(has_project)
        self._act_save.setEnabled(has_editor)
        self._act_save_all.setEnabled(self._tabs.count() > 0)

    @staticmethod
    def _extract_editor(widget: QWidget | None) -> CodeEditor | None:
        if isinstance(widget, CodeEditor):
            return widget
        if isinstance(widget, LadderProgramWorkspace):
            return widget.code_editor
        return None

    def current_editor(self) -> CodeEditor | None:
        return self._extract_editor(self._tabs.currentWidget())

    def current_ladder_workspace(self) -> LadderProgramWorkspace | None:
        widget = self._tabs.currentWidget()
        return widget if isinstance(widget, LadderProgramWorkspace) else None

    def new_project(self) -> None:
        dlg = NewProjectDialog(Path.cwd(), self)
        if dlg.exec() != NewProjectDialog.DialogCode.Accepted:
            return
        vals = dlg.values()
        target_dir = Path(vals["parent_dir"]) / vals["name"]
        try:
            loaded = self._manager.init_project(
                target_dir,
                name=vals["name"],
                family=vals["family"],
                model=vals["model"] or None,
                author=vals["author"],
                description=vals["description"],
            )
        except ProjectError as exc:
            QMessageBox.critical(self, "Project Creation Failed", str(exc))
            return
        self._close_all_tabs()
        self._set_loaded_project(loaded)
        self._diagnostics.append_output(
            f"[{utc_now_iso()}] Created project '{loaded.config.name}' at {loaded.root}"
        )
        if loaded.config.programs:
            self.open_file(loaded.root / loaded.config.programs[0].path)

    def open_project_dialog(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Open DeltaForge Project Folder", str(Path.cwd())
        )
        if chosen:
            self.open_project(Path(chosen))

    def open_project(self, project_dir: Path) -> None:
        try:
            loaded = self._manager.load_project(project_dir)
        except ProjectError as exc:
            QMessageBox.critical(self, "Open Project Failed", str(exc))
            return
        self._close_all_tabs()
        self._set_loaded_project(loaded)
        self._diagnostics.append_output(
            f"[{utc_now_iso()}] Opened project '{loaded.config.name}' ({loaded.root})"
        )
        self.validate_project()
        if loaded.config.programs:
            first_file = loaded.root / loaded.config.programs[0].path
            if first_file.is_file():
                self.open_file(first_file)

    def refresh_project(self) -> None:
        if self._loaded is None:
            return
        try:
            loaded = self._manager.load_project(self._loaded.root)
        except ProjectError as exc:
            QMessageBox.warning(self, "Refresh Failed", str(exc))
            return
        self._set_loaded_project(loaded)

    def _set_loaded_project(self, loaded: LoadedProject) -> None:
        self._loaded = loaded
        self._explorer.set_project(loaded)
        self._device_browser.set_project(loaded)
        hw = loaded.config.hardware
        self._status_target.setText(
            f"Target: {hw.family} ({hw.model}) | ISPSoft {hw.ispsoft_version}"
        )
        self.setWindowTitle(
            f"{loaded.config.name} — DeltaForge IDE v{__version__}"
        )
        self._update_action_states()

    def new_program(self) -> None:
        if self._loaded is None:
            return
        dlg = NewProgramDialog(self)
        if dlg.exec() != NewProgramDialog.DialogCode.Accepted:
            return
        name, fmt, desc = dlg.values()
        try:
            ref = self._manager.add_program(
                self._loaded.root, name, fmt, description=desc
            )
        except ProjectError as exc:
            QMessageBox.critical(self, "Add Program Failed", str(exc))
            return
        self.refresh_project()
        self.open_file(self._loaded.root / ref.path)

    def open_file(self, path: Path) -> None:
        resolved = path.resolve()
        if not resolved.is_file():
            return

        for idx in range(self._tabs.count()):
            ed = self._extract_editor(self._tabs.widget(idx))
            if ed is not None and ed.file_path == resolved:
                self._tabs.setCurrentIndex(idx)
                return

        try:
            content = resolved.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            QMessageBox.critical(self, "Open File Failed", str(exc))
            return

        var_names = [v.name for v in self._loaded.variables] if self._loaded else []
        if resolved.suffix.lower() == ".ldsl":
            tab_widget: QWidget = LadderProgramWorkspace(
                file_path=resolved,
                initial_text=content,
                project_variables=var_names,
            )
            editor = tab_widget.code_editor  # type: ignore[attr-defined]
        else:
            editor = CodeEditor(file_path=resolved)
            if editor.is_language_mode:
                editor.set_project_variables(var_names)
            editor.setPlainText(content)
            editor.document().setModified(False)
            if editor.is_language_mode:
                editor.refresh_diagnostics()
            tab_widget = editor

        editor.modificationChanged.connect(
            lambda dirty, w=tab_widget, fp=resolved: self._update_tab_title(w, fp, dirty)
        )
        editor.cursor_position_changed.connect(self._on_editor_cursor)

        self._welcome_widget.hide()
        self._tabs.show()
        tab_idx = self._tabs.addTab(tab_widget, resolved.name)
        self._tabs.setTabToolTip(tab_idx, str(resolved))
        self._tabs.setCurrentIndex(tab_idx)
        self._update_action_states()

    def _update_tab_title(self, tab_widget: QWidget, file_path: Path, dirty: bool) -> None:
        idx = self._tabs.indexOf(tab_widget)
        if idx >= 0:
            label = file_path.name + (" *" if dirty else "")
            self._tabs.setTabText(idx, label)

    def _on_editor_cursor(self, line: int, col: int) -> None:
        self._status_cursor.setText(f"Ln {line}, Col {col}")

    def _on_tab_changed(self, _idx: int) -> None:
        editor = self.current_editor()
        if editor:
            c = editor.textCursor()
            self._status_cursor.setText(
                f"Ln {c.blockNumber() + 1}, Col {c.columnNumber() + 1}"
            )
        self._update_action_states()

    def save_current_tab(self) -> bool:
        editor = self.current_editor()
        if editor is None:
            return True
        return self._save_editor(editor)

    def save_all_tabs(self) -> bool:
        all_ok = True
        for idx in range(self._tabs.count()):
            editor = self._extract_editor(self._tabs.widget(idx))
            if editor is not None:
                if not self._save_editor(editor):
                    all_ok = False
        if self._loaded:
            self.refresh_project()
        return all_ok

    def _save_editor(self, editor: CodeEditor) -> bool:
        if editor.file_path is None:
            return True
        try:
            editor.file_path.write_text(editor.toPlainText(), encoding="utf-8")
            editor.document().setModified(False)
            self._diagnostics.append_output(f"Saved {editor.file_path}")
            return True
        except OSError as exc:
            QMessageBox.critical(self, "Save Failed", str(exc))
            return False

    def _close_tab(self, index: int) -> None:
        editor = self._extract_editor(self._tabs.widget(index))
        if editor is not None and editor.document().isModified():
            name = editor.file_path.name if editor.file_path else "Untitled"
            choice = QMessageBox.question(
                self,
                "Unsaved Changes",
                f"Save changes to '{name}' before closing?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if choice == QMessageBox.StandardButton.Cancel:
                return
            if choice == QMessageBox.StandardButton.Save and not self._save_editor(editor):
                return
        self._tabs.removeTab(index)
        if self._tabs.count() == 0:
            self._tabs.hide()
            self._welcome_widget.show()
        self._update_action_states()

    def _close_all_tabs(self) -> None:
        while self._tabs.count() > 0:
            self._tabs.removeTab(0)
        self._tabs.hide()
        self._welcome_widget.show()

    def validate_project(self) -> None:
        if self._loaded is None:
            return
        self.save_all_tabs()
        report = self._validator.validate_project(self._loaded.root, write_report=True)
        self._diagnostics.set_report(report)
        self._apply_report_to_editors(report)
        self._diagnostics.append_output(
            f"[validate] {report.project_name}: "
            f"{'VALID' if report.is_valid else 'INVALID'} "
            f"({report.error_count} errors, {report.warning_count} warnings, "
            f"{report.info_count} info)"
        )

    def _apply_report_to_editors(self, report) -> None:
        if self._loaded is None:
            return
        by_path: dict[Path, list] = {}
        for diag in report.diagnostics:
            if diag.file:
                resolved = (self._loaded.root / diag.file).resolve()
                by_path.setdefault(resolved, []).append(diag)
        var_names = [v.name for v in self._loaded.variables]
        for idx in range(self._tabs.count()):
            editor = self._extract_editor(self._tabs.widget(idx))
            if editor is not None and editor.file_path:
                if editor.is_language_mode:
                    editor.set_project_variables(var_names)
                editor.set_diagnostics(by_path.get(editor.file_path, []))

    def build_project(self) -> None:
        if self._loaded is None:
            return
        self.save_all_tabs()
        result = self._exporter.build_project(self._loaded.root, write_reports=True)
        self._diagnostics.set_report(result.report)
        if result.success:
            self._diagnostics.append_output(
                f"[build] Succeeded -> {result.ir_path}"
            )
        else:
            self._diagnostics.append_output(
                "[build] Failed due to validation errors."
            )
        self._diagnostics.show_output_tab()
        self.refresh_project()

    def export_source(self) -> None:
        if self._loaded is None:
            return
        self.save_all_tabs()
        result = self._exporter.export_source_bundle(self._loaded.root)
        if result.build_result:
            self._diagnostics.set_report(result.build_result.report)
        if result.success:
            self._diagnostics.append_output(
                f"[export] Source bundle exported -> {result.export_dir}\n"
                f"         Note: {result.note}"
            )
            QMessageBox.information(
                self,
                "Source Bundle Exported",
                f"Exported source bundle to:\n{result.export_dir}\n\n"
                f"Note: {result.note}",
            )
        else:
            self._diagnostics.append_output("[export] Export aborted due to errors.")
            QMessageBox.warning(
                self,
                "Export Failed",
                "Project validation failed. Fix errors in Diagnostics before exporting.",
            )
        self.refresh_project()

    def configure_target(self) -> None:
        if self._loaded is None:
            return
        hw = self._loaded.config.hardware
        dlg = HardwareTargetDialog(hw.family, hw.model, hw.firmware, self)
        if dlg.exec() != HardwareTargetDialog.DialogCode.Accepted:
            return
        family, model, firmware = dlg.values()
        self._manager.update_hardware_target(self._loaded.root, family, model, firmware)
        self.refresh_project()
        self.validate_project()

    def _open_diagnostic_location(self, rel_file: str, line: int, column: int) -> None:
        if self._loaded is None:
            return
        target = (self._loaded.root / rel_file).resolve()
        if target.is_file():
            self.open_file(target)
            if ws := self.current_ladder_workspace():
                ws.switch_to_text()
            if line > 0 and (editor := self.current_editor()):
                editor.goto_location(line, column)

    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        for idx in range(self._tabs.count()):
            editor = self._extract_editor(self._tabs.widget(idx))
            if editor is not None and editor.document().isModified():
                choice = QMessageBox.question(
                    self,
                    "Unsaved Changes",
                    "Save all modified files before exiting DeltaForge?",
                    QMessageBox.StandardButton.Save
                    | QMessageBox.StandardButton.Discard
                    | QMessageBox.StandardButton.Cancel,
                )
                if choice == QMessageBox.StandardButton.Cancel:
                    event.ignore()
                    return
                if choice == QMessageBox.StandardButton.Save:
                    if not self.save_all_tabs():
                        event.ignore()
                        return
                break
        event.accept()


def launch_ide(project_path: str | None = None) -> int:
    """Create QApplication, apply engineering theme, and show DeltaForgeMainWindow."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(INDUSTRIAL_QSS)
    window = DeltaForgeMainWindow(initial_project=project_path)
    window.show()
    return app.exec()


def main(argv: Sequence[str] | None = None) -> int:
    args = list(argv) if argv is not None else sys.argv[1:]
    project_arg = args[0] if args else None
    return launch_ide(project_arg)


if __name__ == "__main__":
    raise SystemExit(main())

"""Headless smoke tests for the PySide6 desktop IDE."""

import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from deltaforge.models.project import ProgramFormat
from deltaforge.project.manager import ProjectManager
from deltaforge.ui.dialogs import HardwareTargetDialog
from deltaforge.ui.main_window import DeltaForgeMainWindow


def test_ide_opens_project_edits_validates_and_builds(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    assert app is not None

    manager = ProjectManager()
    proj_dir = tmp_path / "UiTestProj"
    manager.init_project(proj_dir, name="UiTestProj")
    (proj_dir / "variables" / "symbols.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "variables": [{"name": "ConveyorRun", "data_type": "BOOL"}],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    window = DeltaForgeMainWindow(initial_project=proj_dir)
    try:
        editor = window.current_editor()
        assert editor is not None
        assert editor.file_path == (proj_dir / "programs" / "main.st").resolve()
        assert editor.is_st_mode is True

        # Autocomplete includes ST keywords, data types, operators, and project variables
        words = set(editor.completion_words())
        assert {"PROGRAM", "BOOL", "AND", "ConveyorRun"}.issubset(words)

        # Simulate user edit via text cursor, then save, validate, and build
        editor.moveCursor(editor.textCursor().MoveOperation.End)
        editor.insertPlainText("\n(* Edited in IDE *)\n")
        assert editor.document().isModified() is True
        assert window.save_current_tab() is True
        assert editor.document().isModified() is False

        window.validate_project()
        window.build_project()
        assert (proj_dir / "build" / "project_ir.json").is_file()
        assert (proj_dir / "reports" / "validation_report.json").is_file()

        # Verify error indicators and diagnostics navigation
        editor.setPlainText("PROGRAM Main\nVAR\n x : INT;\nEND_VAR\nx := ;\nEND_PROGRAM\n")
        window.validate_project()
        assert any(d.severity.value == "error" for d in editor.diagnostics())

        window._open_diagnostic_location("programs/main.st", 5, 6)
        cursor = editor.textCursor()
        assert cursor.blockNumber() + 1 == 5
        assert cursor.columnNumber() + 1 == 6

        # Verify file-type-aware Ladder DSL workspace in MainWindow
        manager.add_program(proj_dir, "LadderCell", ProgramFormat.LADDER_DSL)
        ldsl_file = proj_dir / "programs" / "laddercell.ldsl"
        ldsl_file.write_text(
            "PROGRAM LadderCell\nNETWORK 0\n  NO StartBtn\n  OUT Y0\nEND_PROGRAM\n",
            encoding="utf-8",
        )
        window.open_file(ldsl_file)
        ws = window.current_ladder_workspace()
        assert ws is not None
        ld_editor = window.current_editor()
        assert ld_editor is not None
        assert ld_editor.is_ladder_mode is True
        assert ld_editor.is_st_mode is False
        ld_words = set(ld_editor.completion_words())
        assert {"NETWORK", "BRANCH", "RESET", "ConveyorRun"}.issubset(ld_words)

        # Switch to Graphical mode, add contact, save, and build IR
        assert ws.switch_to_graphical(interactive=False) is True
        ws.canvas.select_path((0, 0))
        ws.toolbar.act_insert_series.trigger()
        assert "SeriesContact" in ld_editor.toPlainText()
        assert window.save_current_tab() is True
        window.build_project()
        assert (proj_dir / "build" / "project_ir.json").is_file()

        # Diagnostic navigation switches workspace back to Text mode at (line, col)
        ld_editor.setPlainText(
            "PROGRAM LadderCell\nNETWORK 0\n  OUT Y0\n  NO X1\nEND_PROGRAM\n"
        )
        ld_editor.refresh_diagnostics()
        assert any(d.code == "DF-SYN-106" for d in ld_editor.diagnostics())

        window._open_diagnostic_location("programs/laddercell.ldsl", 4, 3)
        assert ws.current_mode == "text"
        ld_cursor = ld_editor.textCursor()
        assert ld_cursor.blockNumber() + 1 == 4
        assert ld_cursor.columnNumber() + 1 == 3

        # Verify HardwareTargetDialog exposes CPU models, firmware, and provenance
        dlg = HardwareTargetDialog("DVP", "DVP14SS2", "2.8")
        assert dlg.values() == ("DVP", "DVP14SS2", "2.8")
        dlg.close()
    finally:
        window.close()

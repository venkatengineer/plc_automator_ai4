"""Tests for DeltaForge ValidationEngine."""

import json
import shutil
from pathlib import Path

from deltaforge.models.diagnostics import DiagnosticCategory, Severity
from deltaforge.models.project import ProgramFormat
from deltaforge.project.manager import ProjectManager
from deltaforge.validation.engine import ValidationEngine


def test_valid_project_passes_structure_but_flags_unknown_hardware(
    tmp_path: Path,
) -> None:
    manager = ProjectManager()
    validator = ValidationEngine(manager=manager)
    proj = tmp_path / "PumpStation"
    manager.init_project(proj, name="PumpStation")

    report = validator.validate_project(proj, write_report=True)
    assert report.is_valid is True
    assert report.structure_valid is True
    assert report.syntax_checked is True
    assert report.hardware_verified is False
    assert report.engineering_review_required is True
    assert (proj / "reports" / "validation_report.json").is_file()

    codes = {d.code for d in report.diagnostics}
    assert "DF-HW-001" in codes
    assert "DF-SAFE-001" in codes
    assert "DF-SYN-010" in codes


def test_missing_directory_and_missing_program_produce_errors(tmp_path: Path) -> None:
    manager = ProjectManager()
    validator = ValidationEngine(manager=manager)
    proj = tmp_path / "BrokenProj"
    manager.init_project(proj, name="BrokenProj")

    (proj / "programs" / "main.st").unlink()
    shutil.rmtree(proj / "reports")

    report = validator.validate_project(proj, write_report=False)
    assert report.is_valid is False
    assert report.structure_valid is False
    error_codes = {
        d.code for d in report.diagnostics if d.severity == Severity.ERROR
    }
    assert "DF-PROJ-003" in error_codes
    assert "DF-PROJ-011" in error_codes


def test_path_traversal_in_project_json_is_rejected(tmp_path: Path) -> None:
    manager = ProjectManager()
    validator = ValidationEngine(manager=manager)
    proj = tmp_path / "EscapeProj"
    manager.init_project(proj, name="EscapeProj")

    manifest_path = proj / "project.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    data["programs"][0]["path"] = "../outside.st"
    manifest_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    report = validator.validate_project(proj)
    assert report.is_valid is False
    assert any(d.code == "DF-PROJ-009" for d in report.diagnostics)


def test_physical_device_binding_under_unknown_hardware_warns(tmp_path: Path) -> None:
    manager = ProjectManager()
    validator = ValidationEngine(manager=manager)
    proj = tmp_path / "BoundVarProj"
    manager.init_project(proj, name="BoundVarProj")

    symbols_path = proj / "variables" / "symbols.json"
    symbols_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "variables": [
                    {"name": "StartBtn", "data_type": "BOOL", "device": "X0"}
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    report = validator.validate_project(proj)
    assert report.is_valid is True
    hw_warnings = [
        d
        for d in report.diagnostics
        if d.category == DiagnosticCategory.HARDWARE and d.code == "DF-HW-003"
    ]
    assert len(hw_warnings) == 1


def test_mixed_st_and_ladder_project_validates_syntax_and_flags_hw_refs(
    tmp_path: Path,
) -> None:
    manager = ProjectManager()
    validator = ValidationEngine(manager=manager)
    proj = tmp_path / "MixedProj"
    manager.init_project(proj, name="MixedProj")
    manager.add_program(proj, "LadderRungs", ProgramFormat.LADDER_DSL)

    (proj / "programs" / "ladderrungs.ldsl").write_text(
        """PROGRAM LadderRungs
NETWORK 0 "Motor"
  NO X0
  TON T0 PRESET 20
  OUT Y0
END_PROGRAM
""",
        encoding="utf-8",
    )

    report = validator.validate_project(proj)
    assert report.is_valid is True
    assert report.syntax_checked is True
    assert report.hardware_verified is False
    assert report.engineering_review_required is True
    hw_codes = [
        d for d in report.diagnostics if d.category == DiagnosticCategory.HARDWARE
    ]
    assert any(d.code == "DF-HW-004" for d in hw_codes)

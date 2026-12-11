"""Tests for DeltaForge ProjectManager."""

from pathlib import Path

import pytest

from deltaforge.models.project import ProgramFormat
from deltaforge.project.manager import (
    PROJECT_DIRS,
    ProjectAlreadyExistsError,
    ProjectManager,
    ProjectNotFoundError,
    ProjectValidationError,
)


def test_init_and_load_project(tmp_path: Path) -> None:
    manager = ProjectManager()
    project_dir = tmp_path / "ConveyorLine"

    loaded = manager.init_project(
        project_dir,
        name="ConveyorLine",
        author="ControlsEng",
        description="Initial test project",
    )

    assert loaded.root == project_dir.resolve()
    assert loaded.config.name == "ConveyorLine"
    assert loaded.config.hardware.family == "UNKNOWN"
    assert loaded.config.hardware.model == "UNKNOWN"
    assert loaded.hardware_profile.is_unknown is True

    for dirname in PROJECT_DIRS:
        assert (project_dir / dirname).is_dir()
    assert (project_dir / "project.json").is_file()
    assert (project_dir / "AGENTS.md").is_file()
    assert (project_dir / "programs" / "main.st").is_file()
    assert (project_dir / "variables" / "symbols.json").is_file()
    assert (project_dir / "hardware" / "target.json").is_file()

    # Resolve from nested directory
    resolved = manager.resolve_project_root(project_dir / "programs")
    assert resolved == project_dir.resolve()


def test_init_existing_project_without_overwrite_fails(tmp_path: Path) -> None:
    manager = ProjectManager()
    project_dir = tmp_path / "ProjA"
    manager.init_project(project_dir, name="ProjA")

    with pytest.raises(ProjectAlreadyExistsError):
        manager.init_project(project_dir, name="ProjA")


def test_add_programs_and_update_target(tmp_path: Path) -> None:
    manager = ProjectManager()
    project_dir = tmp_path / "Cell01"
    loaded = manager.init_project(project_dir, name="Cell01")

    ref_ldsl = manager.add_program(
        project_dir,
        "InterlockRungs",
        ProgramFormat.LADDER_DSL,
        description="Safety interlock ladder",
    )
    assert ref_ldsl.path == "programs/interlockrungs.ldsl"
    assert ref_ldsl.execution_order == 1
    assert (project_dir / ref_ldsl.path).is_file()

    updated = manager.update_hardware_target(project_dir, "AS", "AS300-UNVERIFIED")
    assert updated.config.hardware.family == "AS"
    assert updated.config.hardware.model == "AS300-UNVERIFIED"
    assert updated.hardware_profile.profile_verified is False

    reloaded = manager.load_project(project_dir)
    assert len(reloaded.config.programs) == 2
    assert reloaded.config.hardware.family == "AS"


def test_invalid_identifiers_and_missing_project(tmp_path: Path) -> None:
    manager = ProjectManager()
    with pytest.raises(ProjectValidationError):
        manager.init_project(tmp_path / "bad", name="123-invalid")

    with pytest.raises(ProjectNotFoundError):
        manager.load_project(tmp_path)

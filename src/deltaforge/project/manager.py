"""Project creation, loading, saving, and file management."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deltaforge.hardware.base import HardwareProfile
from deltaforge.hardware.profiles import HardwareRegistry, get_default_registry
from deltaforge.models.ir import VariableIR
from deltaforge.models.project import (
    HardwareTargetRef,
    ProgramFormat,
    ProgramRef,
    ProjectConfig,
    utc_now_iso,
)
from deltaforge.project.templates import (
    render_agents_md,
    render_starter_ldsl,
    render_starter_st,
    render_symbols_json,
)


PROJECT_DIRS: tuple[str, ...] = (
    "programs",
    "variables",
    "hardware",
    "build",
    "reports",
)

_SAFE_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")


class ProjectError(Exception):
    """Base error for DeltaForge project operations."""


class ProjectNotFoundError(ProjectError):
    """Raised when a DeltaForge project cannot be found."""


class ProjectAlreadyExistsError(ProjectError):
    """Raised when initializing into an existing project without overwrite."""


class ProjectValidationError(ProjectError):
    """Raised when project inputs or configuration are invalid."""


@dataclass(slots=True)
class LoadedProject:
    """In-memory representation of an opened DeltaForge project."""

    root: Path
    config: ProjectConfig
    hardware_profile: HardwareProfile
    variables: list[VariableIR]


class ProjectManager:
    """Manages DeltaForge project directories, manifests, and source files."""

    def __init__(self, registry: HardwareRegistry | None = None) -> None:
        self._registry = registry or get_default_registry()

    @staticmethod
    def resolve_project_root(start_path: Path | str | None = None) -> Path:
        """Locate the nearest directory containing project.json.

        Checks the given directory first, then walks parent directories.
        """
        base = Path(start_path or Path.cwd()).resolve()
        if base.is_file() and base.name == "project.json":
            return base.parent
        for candidate in (base, *base.parents):
            if (candidate / "project.json").is_file():
                return candidate
        raise ProjectNotFoundError(
            f"No DeltaForge project (project.json) found at or above: {base}"
        )

    @staticmethod
    def validate_identifier(name: str, label: str = "Name") -> str:
        cleaned = name.strip()
        if not cleaned or not _SAFE_NAME_RE.match(cleaned):
            raise ProjectValidationError(
                f"{label} {name!r} must start with a letter and contain only "
                "letters, digits, underscores, or hyphens."
            )
        return cleaned

    def init_project(
        self,
        target_dir: Path | str,
        name: str | None = None,
        *,
        family: str = "UNKNOWN",
        model: str | None = None,
        firmware: str = "",
        author: str = "",
        description: str = "",
        overwrite: bool = False,
    ) -> LoadedProject:
        """Create a new DeltaForge project with standard directories and AI docs."""
        root = Path(target_dir).resolve()
        project_name = self.validate_identifier(
            name if name is not None else root.name, label="Project name"
        )
        profile = self._registry.get_profile(family, model)

        manifest_path = root / "project.json"
        if manifest_path.exists() and not overwrite:
            raise ProjectAlreadyExistsError(
                f"Project already exists at {root} (use overwrite to replace)."
            )

        root.mkdir(parents=True, exist_ok=True)
        for dirname in PROJECT_DIRS:
            (root / dirname).mkdir(parents=True, exist_ok=True)

        hw_model = model.strip() if model and model.strip() else profile.model
        hw_notes = profile.description
        hw_ref = HardwareTargetRef(
            manufacturer=profile.manufacturer,
            ispsoft_version=profile.ispsoft_reference,
            family=profile.family.value,
            model=hw_model,
            firmware=firmware.strip(),
            verified=profile.profile_verified,
            notes=hw_notes,
        )

        starter_program = ProgramRef(
            name="Main",
            path="programs/main.st",
            format=ProgramFormat.ST,
            execution_order=0,
            enabled=True,
            description="Primary entry Structured Text program.",
        )

        config = ProjectConfig(
            name=project_name,
            description=description,
            author=author,
            hardware=hw_ref,
            programs=[starter_program],
            variable_files=["variables/symbols.json"],
        )

        # Write project files
        manifest_path.write_text(config.to_json(), encoding="utf-8")
        (root / "AGENTS.md").write_text(
            render_agents_md(config, profile), encoding="utf-8"
        )
        (root / "programs" / "main.st").write_text(
            render_starter_st("Main"), encoding="utf-8"
        )
        (root / "variables" / "symbols.json").write_text(
            render_symbols_json(), encoding="utf-8"
        )
        (root / "hardware" / "target.json").write_text(
            json.dumps(
                {
                    "target": hw_ref.to_dict(),
                    "profile": profile.to_dict(),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        (root / "build" / ".gitkeep").write_text("", encoding="utf-8")
        (root / "reports" / ".gitkeep").write_text("", encoding="utf-8")

        return self.load_project(root)

    def load_project(self, project_dir: Path | str) -> LoadedProject:
        """Load an existing DeltaForge project from disk."""
        root = self.resolve_project_root(project_dir)
        manifest_path = root / "project.json"
        try:
            raw = manifest_path.read_text(encoding="utf-8")
            config = ProjectConfig.from_json(raw)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            raise ProjectValidationError(
                f"Failed to load {manifest_path}: {exc}"
            ) from exc

        try:
            profile = self._registry.get_profile(
                config.hardware.family, config.hardware.model
            )
        except ValueError:
            profile = self._registry.get_profile("UNKNOWN")

        variables = self._load_variables(root, config.variable_files)
        return LoadedProject(
            root=root,
            config=config,
            hardware_profile=profile,
            variables=variables,
        )

    def _load_variables(
        self, root: Path, variable_files: list[str]
    ) -> list[VariableIR]:
        variables: list[VariableIR] = []
        for rel_path in variable_files:
            path = (root / rel_path).resolve()
            if not self._is_within(path, root) or not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            raw_vars = data.get("variables", [])
            if isinstance(raw_vars, list):
                for item in raw_vars:
                    if isinstance(item, dict) and "name" in item and "data_type" in item:
                        variables.append(VariableIR.from_dict(item))
        return variables

    @property
    def registry(self) -> HardwareRegistry:
        return self._registry

    def update_hardware_target(
        self,
        project_dir: Path | str,
        family: str,
        model: str | None = None,
        firmware: str | None = None,
    ) -> LoadedProject:
        """Reload project, update hardware family/model/firmware, and persist configuration."""
        project = self.load_project(project_dir)
        profile = self._registry.get_profile(family, model)
        hw = project.config.hardware
        hw.family = profile.family.value
        hw.model = model.strip() if model and model.strip() else profile.model
        if firmware is not None:
            hw.firmware = firmware.strip()
        hw.verified = profile.profile_verified
        hw.notes = profile.description
        project.hardware_profile = profile
        self.save_config(project)
        return project

    def save_config(self, project: LoadedProject) -> None:
        """Persist updated project.json and hardware/target.json."""
        project.config.updated_at = utc_now_iso()
        (project.root / "project.json").write_text(
            project.config.to_json(), encoding="utf-8"
        )
        target_dir = project.root / "hardware"
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "target.json").write_text(
            json.dumps(
                {
                    "target": project.config.hardware.to_dict(),
                    "profile": project.hardware_profile.to_dict(),
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    def add_program(
        self,
        project_dir: Path | str,
        name: str,
        fmt: ProgramFormat,
        *,
        description: str = "",
    ) -> ProgramRef:
        """Create a new ST or Ladder DSL program file and register it in project.json."""
        loaded = self.load_project(project_dir)
        prog_name = self.validate_identifier(name, label="Program name")

        if any(p.name.lower() == prog_name.lower() for p in loaded.config.programs):
            raise ProjectValidationError(
                f"A program named {prog_name!r} already exists in project.json."
            )

        ext = ".st" if fmt == ProgramFormat.ST else ".ldsl"
        rel_path = f"programs/{prog_name.lower()}{ext}"
        full_path = (loaded.root / rel_path).resolve()
        if not self._is_within(full_path, loaded.root / "programs"):
            raise ProjectValidationError(f"Invalid program path: {rel_path}")
        if full_path.exists():
            raise ProjectAlreadyExistsError(
                f"Program file already exists: {rel_path}"
            )

        full_path.parent.mkdir(parents=True, exist_ok=True)
        content = (
            render_starter_st(prog_name)
            if fmt == ProgramFormat.ST
            else render_starter_ldsl(prog_name)
        )
        full_path.write_text(content, encoding="utf-8")

        next_order = (
            max((p.execution_order for p in loaded.config.programs), default=-1) + 1
        )
        ref = ProgramRef(
            name=prog_name,
            path=rel_path,
            format=fmt,
            execution_order=next_order,
            enabled=True,
            description=description,
        )
        loaded.config.programs.append(ref)
        self.save_config(loaded)
        return ref

    @staticmethod
    def _is_within(path: Path, parent: Path) -> bool:
        try:
            path.resolve().relative_to(parent.resolve())
            return True
        except ValueError:
            return False

    @staticmethod
    def list_project_files(project_dir: Path | str) -> list[Path]:
        """Return sorted relative paths of files inside a project."""
        root = Path(project_dir).resolve()
        files: list[Path] = []
        for item in sorted(root.rglob("*")):
            if item.is_file() and item.name != ".gitkeep":
                files.append(item.relative_to(root))
        return files

"""Project configuration schema for DeltaForge projects (project.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


PROJECT_SCHEMA_VERSION = "1.0"


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class ProgramFormat(str, Enum):
    """Supported program source formats in a DeltaForge project."""

    ST = "st"
    LADDER_DSL = "ldsl"


@dataclass(slots=True)
class ProgramRef:
    """Reference to a PLC program file inside a project."""

    name: str
    path: str
    format: ProgramFormat
    execution_order: int = 0
    enabled: bool = True
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": self.path,
            "format": self.format.value,
            "execution_order": self.execution_order,
            "enabled": self.enabled,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProgramRef:
        return cls(
            name=str(data["name"]),
            path=str(data["path"]),
            format=ProgramFormat(data["format"]),
            execution_order=int(data.get("execution_order", 0)),
            enabled=bool(data.get("enabled", True)),
            description=str(data.get("description", "")),
        )


@dataclass(slots=True)
class HardwareTargetRef:
    """Hardware target declaration stored in project.json and hardware/target.json."""

    manufacturer: str = "Delta Electronics"
    ispsoft_version: str = "3.24"
    family: str = "UNKNOWN"
    model: str = "UNKNOWN"
    firmware: str = ""
    verified: bool = False
    notes: str = (
        "PLC model not yet identified. Do not assume device ranges or "
        "instruction availability until verified against Delta documentation."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "manufacturer": self.manufacturer,
            "ispsoft_version": self.ispsoft_version,
            "family": self.family,
            "model": self.model,
            "firmware": self.firmware,
            "verified": self.verified,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> HardwareTargetRef:
        return cls(
            manufacturer=str(data.get("manufacturer", "Delta Electronics")),
            ispsoft_version=str(data.get("ispsoft_version", "3.24")),
            family=str(data.get("family", "UNKNOWN")),
            model=str(data.get("model", "UNKNOWN")),
            firmware=str(data.get("firmware", "")),
            verified=bool(data.get("verified", False)),
            notes=str(data.get("notes", "")),
        )


@dataclass(slots=True)
class ProjectConfig:
    """Root configuration model stored in project.json."""

    name: str
    schema_version: str = PROJECT_SCHEMA_VERSION
    description: str = ""
    author: str = ""
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    hardware: HardwareTargetRef = field(default_factory=HardwareTargetRef)
    programs: list[ProgramRef] = field(default_factory=list)
    variable_files: list[str] = field(
        default_factory=lambda: ["variables/symbols.json"]
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "name": self.name,
            "description": self.description,
            "author": self.author,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "hardware": self.hardware.to_dict(),
            "programs": [p.to_dict() for p in self.programs],
            "variable_files": list(self.variable_files),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent) + "\n"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProjectConfig:
        if "name" not in data or not str(data["name"]).strip():
            raise ValueError("project.json must contain a non-empty 'name' field")
        return cls(
            schema_version=str(data.get("schema_version", PROJECT_SCHEMA_VERSION)),
            name=str(data["name"]),
            description=str(data.get("description", "")),
            author=str(data.get("author", "")),
            created_at=str(data.get("created_at", "")),
            updated_at=str(data.get("updated_at", "")),
            hardware=HardwareTargetRef.from_dict(data.get("hardware", {})),
            programs=[ProgramRef.from_dict(p) for p in data.get("programs", [])],
            variable_files=[str(v) for v in data.get("variable_files", [])],
        )

    @classmethod
    def from_json(cls, raw: str) -> ProjectConfig:
        return cls.from_dict(json.loads(raw))

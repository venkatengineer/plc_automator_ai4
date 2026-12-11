"""Structured diagnostic models for validation, hardware checks, and safety notices."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    """Severity level for a DeltaForge diagnostic."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class DiagnosticCategory(str, Enum):
    """Distinguishes structural/syntax validation from hardware and safety checks."""

    PROJECT = "project"
    SYNTAX = "syntax"
    HARDWARE = "hardware"
    SAFETY = "safety"
    EXPORT = "export"


@dataclass(slots=True)
class Diagnostic:
    """Single validation or engineering diagnostic message."""

    code: str
    message: str
    severity: Severity
    category: DiagnosticCategory
    file: str | None = None
    line: int | None = None
    column: int | None = None
    hint: str | None = None
    cpu_model: str | None = None
    evidence: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize diagnostic to a JSON-compatible dictionary."""
        return {
            "code": self.code,
            "message": self.message,
            "severity": self.severity.value,
            "category": self.category.value,
            "file": self.file,
            "line": self.line,
            "column": self.column,
            "hint": self.hint,
            "cpu_model": self.cpu_model,
            "evidence": self.evidence,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Diagnostic:
        """Deserialize diagnostic from a dictionary."""
        return cls(
            code=str(data["code"]),
            message=str(data["message"]),
            severity=Severity(data["severity"]),
            category=DiagnosticCategory(data["category"]),
            file=data.get("file"),
            line=data.get("line"),
            column=data.get("column"),
            hint=data.get("hint"),
            cpu_model=data.get("cpu_model"),
            evidence=data.get("evidence"),
        )


DEFAULT_SAFETY_NOTICE = (
    "Engineering review required before physical PLC deployment. "
    "Structural or syntax validity does not guarantee machine safety or "
    "hardware compatibility."
)


@dataclass(slots=True)
class DiagnosticReport:
    """Aggregated validation output separating syntax/structure from hardware checks."""

    project_name: str
    hardware_family: str
    hardware_model: str
    diagnostics: list[Diagnostic] = field(default_factory=list)
    structure_valid: bool = True
    syntax_checked: bool = False
    hardware_verified: bool = False
    instruction_compatibility_verified: bool = False
    hardware_verification_status: str = "unknown"
    engineering_review_required: bool = True
    safety_notice: str = DEFAULT_SAFETY_NOTICE

    @property
    def error_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == Severity.WARNING)

    @property
    def info_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == Severity.INFO)

    @property
    def is_valid(self) -> bool:
        """True when zero errors exist (still requires engineering review)."""
        return self.error_count == 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize diagnostic report to a JSON-compatible dictionary."""
        return {
            "project_name": self.project_name,
            "hardware_family": self.hardware_family,
            "hardware_model": self.hardware_model,
            "is_valid": self.is_valid,
            "structure_valid": self.structure_valid,
            "syntax_checked": self.syntax_checked,
            "hardware_verified": self.hardware_verified,
            "instruction_compatibility_verified": self.instruction_compatibility_verified,
            "hardware_verification_status": self.hardware_verification_status,
            "engineering_review_required": self.engineering_review_required,
            "safety_notice": self.safety_notice,
            "counts": {
                "error": self.error_count,
                "warning": self.warning_count,
                "info": self.info_count,
            },
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }

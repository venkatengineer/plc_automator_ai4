"""Ladder Logic DSL Abstract Syntax Tree (AST) node definitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from deltaforge.models.diagnostics import Diagnostic


@dataclass(frozen=True, slots=True)
class SourceSpan:
    """1-based source location span in a Ladder DSL file."""

    line: int
    column: int
    end_line: int | None = None
    end_column: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "line": self.line,
            "column": self.column,
            "end_line": self.end_line,
            "end_column": self.end_column,
        }


@dataclass(frozen=True, slots=True)
class CommentNode:
    """Preserved single-line Ladder DSL comment."""

    text: str
    span: SourceSpan


class LadderNode:
    """Base marker for elements inside a Ladder network or branch."""

    span: SourceSpan


@dataclass(frozen=True, slots=True)
class ContactNode(LadderNode):
    kind: str  # "no" | "nc"
    operand: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CoilNode(LadderNode):
    kind: str  # "out" | "set" | "reset"
    operand: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class TimerNode(LadderNode):
    timer_type: str  # "TON" | "TOF"
    device: str
    preset: int | str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CounterNode(LadderNode):
    counter_type: str  # "CTU" | "CTD"
    device: str
    preset: int | str
    reset_operand: str | None
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class InstructionNode(LadderNode):
    mnemonic: str
    operands: list[str]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class BranchLegNode:
    elements: list[LadderNode]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class BranchNode(LadderNode):
    legs: list[BranchLegNode]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class NetworkNode:
    index: int
    label: str
    elements: list[LadderNode]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class LadderProgramNode:
    name: str
    networks: list[NetworkNode] = field(default_factory=list)
    comments: list[CommentNode] = field(default_factory=list)
    span: SourceSpan = field(default_factory=lambda: SourceSpan(1, 1))


@dataclass(slots=True)
class LadderParseResult:
    """Result of parsing a Ladder Logic DSL (.ldsl) file."""

    program: LadderProgramNode | None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    comments: list[CommentNode] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return self.program is not None and not any(
            d.severity.value == "error" for d in self.diagnostics
        )

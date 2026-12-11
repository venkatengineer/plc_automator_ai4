"""Structured Text (ST) Abstract Syntax Tree (AST) node definitions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from deltaforge.models.diagnostics import Diagnostic


@dataclass(frozen=True, slots=True)
class SourceSpan:
    """1-based source location span in an ST file."""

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
    """Preserved ST comment with source span."""

    text: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class DataTypeRef:
    """Variable data type reference."""

    name: str
    span: SourceSpan


# --- Expressions ---


class Expr:
    """Base marker for ST expression AST nodes."""

    span: SourceSpan


@dataclass(frozen=True, slots=True)
class LiteralExpr(Expr):
    value: bool | int | float | str
    literal_type: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class IdentifierExpr(Expr):
    name: str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class ParenExpr(Expr):
    inner: Expr
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class UnaryExpr(Expr):
    op: str
    operand: Expr
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class BinaryExpr(Expr):
    op: str
    left: Expr
    right: Expr
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CallExpr(Expr):
    callee: str
    arguments: list[Expr]
    span: SourceSpan


# --- Variable Declarations ---


@dataclass(frozen=True, slots=True)
class VarDecl:
    name: str
    data_type: DataTypeRef
    initial_value: Expr | None
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class VarBlock:
    qualifier: str
    declarations: list[VarDecl]
    span: SourceSpan


# --- Statements ---


class Stmt:
    """Base marker for ST statement AST nodes."""

    span: SourceSpan


@dataclass(frozen=True, slots=True)
class AssignStmt(Stmt):
    target: str
    value: Expr
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CallStmt(Stmt):
    call: CallExpr
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class ElsifBranch:
    condition: Expr
    body: list[Stmt]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class IfStmt(Stmt):
    condition: Expr
    then_body: list[Stmt]
    elsifs: list[ElsifBranch]
    else_body: list[Stmt]
    span: SourceSpan


class CaseSelector:
    """Base marker for CASE branch selectors."""

    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CaseValueSelector(CaseSelector):
    value: int | str
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CaseRangeSelector(CaseSelector):
    start: int
    end: int
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CaseBranch:
    selectors: list[CaseSelector]
    body: list[Stmt]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class CaseStmt(Stmt):
    expression: Expr
    branches: list[CaseBranch]
    else_body: list[Stmt]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class ForStmt(Stmt):
    variable: str
    start: Expr
    end: Expr
    step: Expr | None
    body: list[Stmt]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class WhileStmt(Stmt):
    condition: Expr
    body: list[Stmt]
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class RepeatStmt(Stmt):
    body: list[Stmt]
    until_condition: Expr
    span: SourceSpan


@dataclass(frozen=True, slots=True)
class ProgramNode:
    """Top-level ST PROGRAM unit AST."""

    name: str
    var_blocks: list[VarBlock] = field(default_factory=list)
    statements: list[Stmt] = field(default_factory=list)
    comments: list[CommentNode] = field(default_factory=list)
    span: SourceSpan = field(default_factory=lambda: SourceSpan(1, 1))


@dataclass(slots=True)
class ParseResult:
    """Result of parsing an ST source file."""

    program: ProgramNode | None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    comments: list[CommentNode] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return self.program is not None and not any(
            d.severity.value == "error" for d in self.diagnostics
        )

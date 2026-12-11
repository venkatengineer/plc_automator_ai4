"""Shared Intermediate Representation (IR) for DeltaForge PLC programs.

Both Structured Text (ST) and the Ladder Logic DSL lower into this shared
JSON-serializable IR. Milestone 1 defines the core schema and round-trip
serialization; Milestones 2-4 connect parsers and the graphical editor to it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


IR_SCHEMA_VERSION = "1.0"


class SourceLanguage(str, Enum):
    """Supported PLC source representations."""

    ST = "st"
    LADDER_DSL = "ladder_dsl"


class ContactKind(str, Enum):
    """Ladder contact types."""

    NO = "no"
    NC = "nc"
    RISING = "rising"
    FALLING = "falling"


class CoilKind(str, Enum):
    """Ladder coil / bit output types."""

    OUT = "out"
    SET = "set"
    RESET = "reset"
    NEGATED = "negated"


@dataclass(slots=True)
class DeviceIR:
    """Physical or symbolic PLC device reference."""

    address: str
    symbol: str | None = None
    data_type: str = "BOOL"
    comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "address": self.address,
            "symbol": self.symbol,
            "data_type": self.data_type,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DeviceIR:
        return cls(
            address=str(data["address"]),
            symbol=data.get("symbol"),
            data_type=str(data.get("data_type", "BOOL")),
            comment=str(data.get("comment", "")),
        )


@dataclass(slots=True)
class VariableIR:
    """Program or project variable declaration."""

    name: str
    data_type: str
    initial_value: Any = None
    device: str | None = None
    scope: str = "LOCAL"
    comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "data_type": self.data_type,
            "initial_value": self.initial_value,
            "device": self.device,
            "scope": self.scope,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> VariableIR:
        return cls(
            name=str(data["name"]),
            data_type=str(data["data_type"]),
            initial_value=data.get("initial_value"),
            device=data.get("device"),
            scope=str(data.get("scope", "LOCAL")),
            comment=str(data.get("comment", "")),
        )


@dataclass(slots=True)
class ContactIR:
    """Ladder contact element."""

    operand: str
    kind: ContactKind = ContactKind.NO
    comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "element_type": "contact",
            "operand": self.operand,
            "kind": self.kind.value,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ContactIR:
        return cls(
            operand=str(data["operand"]),
            kind=ContactKind(data.get("kind", "no")),
            comment=str(data.get("comment", "")),
        )


@dataclass(slots=True)
class CoilIR:
    """Ladder output coil element."""

    operand: str
    kind: CoilKind = CoilKind.OUT
    comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "element_type": "coil",
            "operand": self.operand,
            "kind": self.kind.value,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CoilIR:
        return cls(
            operand=str(data["operand"]),
            kind=CoilKind(data.get("kind", "out")),
            comment=str(data.get("comment", "")),
        )


@dataclass(slots=True)
class TimerIR:
    """Timer function block or instruction."""

    device: str
    preset: str | int
    timer_type: str = "TON"
    enable_operand: str | None = None
    comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "element_type": "timer",
            "device": self.device,
            "preset": self.preset,
            "timer_type": self.timer_type,
            "enable_operand": self.enable_operand,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TimerIR:
        return cls(
            device=str(data["device"]),
            preset=data["preset"],
            timer_type=str(data.get("timer_type", "TON")),
            enable_operand=data.get("enable_operand"),
            comment=str(data.get("comment", "")),
        )


@dataclass(slots=True)
class CounterIR:
    """Counter function block or instruction."""

    device: str
    preset: str | int
    counter_type: str = "CTU"
    count_operand: str | None = None
    reset_operand: str | None = None
    comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "element_type": "counter",
            "device": self.device,
            "preset": self.preset,
            "counter_type": self.counter_type,
            "count_operand": self.count_operand,
            "reset_operand": self.reset_operand,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CounterIR:
        return cls(
            device=str(data["device"]),
            preset=data["preset"],
            counter_type=str(data.get("counter_type", "CTU")),
            count_operand=data.get("count_operand"),
            reset_operand=data.get("reset_operand"),
            comment=str(data.get("comment", "")),
        )


@dataclass(slots=True)
class InstructionIR:
    """Generic instruction node shared by ST statements and Ladder blocks."""

    mnemonic: str
    operands: list[str] = field(default_factory=list)
    line: int | None = None
    comment: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "element_type": "instruction",
            "mnemonic": self.mnemonic,
            "operands": list(self.operands),
            "line": self.line,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InstructionIR:
        return cls(
            mnemonic=str(data["mnemonic"]),
            operands=[str(op) for op in data.get("operands", [])],
            line=data.get("line"),
            comment=str(data.get("comment", "")),
        )


LadderElementIR = ContactIR | CoilIR | TimerIR | CounterIR | InstructionIR | "BranchIR"


def element_from_dict(data: dict[str, Any]) -> LadderElementIR:
    """Deserialize a tagged IR element dictionary into its typed dataclass."""
    elem_type = data.get("element_type")
    if elem_type == "contact":
        return ContactIR.from_dict(data)
    if elem_type == "coil":
        return CoilIR.from_dict(data)
    if elem_type == "timer":
        return TimerIR.from_dict(data)
    if elem_type == "counter":
        return CounterIR.from_dict(data)
    if elem_type == "instruction":
        return InstructionIR.from_dict(data)
    if elem_type == "branch":
        return BranchIR.from_dict(data)
    raise ValueError(f"Unknown IR element_type: {elem_type!r}")


@dataclass(slots=True)
class BranchIR:
    """Parallel branch container holding two or more parallel element paths."""

    paths: list[list[LadderElementIR]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "element_type": "branch",
            "paths": [[elem.to_dict() for elem in path] for path in self.paths],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BranchIR:
        raw_paths = data.get("paths", [])
        return cls(
            paths=[[element_from_dict(item) for item in path] for path in raw_paths]
        )


@dataclass(slots=True)
class NetworkIR:
    """Single ordered execution network (rung or ST statement block)."""

    index: int
    label: str = ""
    comment: str = ""
    elements: list[LadderElementIR] = field(default_factory=list)
    instructions: list[InstructionIR] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "label": self.label,
            "comment": self.comment,
            "elements": [elem.to_dict() for elem in self.elements],
            "instructions": [inst.to_dict() for inst in self.instructions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NetworkIR:
        return cls(
            index=int(data["index"]),
            label=str(data.get("label", "")),
            comment=str(data.get("comment", "")),
            elements=[element_from_dict(item) for item in data.get("elements", [])],
            instructions=[
                InstructionIR.from_dict(item) for item in data.get("instructions", [])
            ],
        )


@dataclass(slots=True)
class IRLiteralExpr:
    """Literal value inside an IR expression."""

    value: bool | int | float | str
    literal_type: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "expr_type": "literal",
            "value": self.value,
            "literal_type": self.literal_type,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRLiteralExpr:
        return cls(
            value=data["value"],
            literal_type=str(data["literal_type"]),
        )


@dataclass(slots=True)
class IRIdentifierExpr:
    """Variable or symbol reference inside an IR expression."""

    name: str

    def to_dict(self) -> dict[str, Any]:
        return {"expr_type": "identifier", "name": self.name}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRIdentifierExpr:
        return cls(name=str(data["name"]))


@dataclass(slots=True)
class IRUnaryExpr:
    """Unary operation in an IR expression."""

    op: str
    operand: IRExpr

    def to_dict(self) -> dict[str, Any]:
        return {
            "expr_type": "unary",
            "op": self.op,
            "operand": self.operand.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRUnaryExpr:
        return cls(
            op=str(data["op"]),
            operand=ir_expr_from_dict(data["operand"]),
        )


@dataclass(slots=True)
class IRBinaryExpr:
    """Binary operation in an IR expression."""

    op: str
    left: IRExpr
    right: IRExpr

    def to_dict(self) -> dict[str, Any]:
        return {
            "expr_type": "binary",
            "op": self.op,
            "left": self.left.to_dict(),
            "right": self.right.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRBinaryExpr:
        return cls(
            op=str(data["op"]),
            left=ir_expr_from_dict(data["left"]),
            right=ir_expr_from_dict(data["right"]),
        )


@dataclass(slots=True)
class IRCallExpr:
    """Function call expression (partially supported until hardware/lib check)."""

    callee: str
    arguments: list[IRExpr] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "expr_type": "call",
            "callee": self.callee,
            "arguments": [arg.to_dict() for arg in self.arguments],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRCallExpr:
        return cls(
            callee=str(data["callee"]),
            arguments=[ir_expr_from_dict(a) for a in data.get("arguments", [])],
        )


IRExpr = (
    IRLiteralExpr
    | IRIdentifierExpr
    | IRUnaryExpr
    | IRBinaryExpr
    | IRCallExpr
)


def ir_expr_from_dict(data: dict[str, Any]) -> IRExpr:
    """Deserialize an IR expression dictionary."""
    expr_type = data.get("expr_type")
    if expr_type == "literal":
        return IRLiteralExpr.from_dict(data)
    if expr_type == "identifier":
        return IRIdentifierExpr.from_dict(data)
    if expr_type == "unary":
        return IRUnaryExpr.from_dict(data)
    if expr_type == "binary":
        return IRBinaryExpr.from_dict(data)
    if expr_type == "call":
        return IRCallExpr.from_dict(data)
    raise ValueError(f"Unknown IR expr_type: {expr_type!r}")


@dataclass(slots=True)
class IRAssignStmt:
    """Assignment statement (target := value)."""

    target: str
    value: IRExpr
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stmt_type": "assign",
            "target": self.target,
            "value": self.value.to_dict(),
            "line": self.line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRAssignStmt:
        return cls(
            target=str(data["target"]),
            value=ir_expr_from_dict(data["value"]),
            line=data.get("line"),
        )


@dataclass(slots=True)
class IRCallStmt:
    """Standalone function/procedure call statement."""

    callee: str
    arguments: list[IRExpr] = field(default_factory=list)
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stmt_type": "call",
            "callee": self.callee,
            "arguments": [a.to_dict() for a in self.arguments],
            "line": self.line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRCallStmt:
        return cls(
            callee=str(data["callee"]),
            arguments=[ir_expr_from_dict(a) for a in data.get("arguments", [])],
            line=data.get("line"),
        )


@dataclass(slots=True)
class IRIfBranch:
    """Condition and statement body for IF / ELSIF."""

    condition: IRExpr
    body: list[IRStmt] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "condition": self.condition.to_dict(),
            "body": [s.to_dict() for s in self.body],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRIfBranch:
        return cls(
            condition=ir_expr_from_dict(data["condition"]),
            body=[ir_stmt_from_dict(s) for s in data.get("body", [])],
        )


@dataclass(slots=True)
class IRIfStmt:
    """IF / ELSIF / ELSE conditional statement."""

    branches: list[IRIfBranch] = field(default_factory=list)
    else_body: list[IRStmt] = field(default_factory=list)
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stmt_type": "if",
            "branches": [b.to_dict() for b in self.branches],
            "else_body": [s.to_dict() for s in self.else_body],
            "line": self.line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRIfStmt:
        return cls(
            branches=[IRIfBranch.from_dict(b) for b in data.get("branches", [])],
            else_body=[ir_stmt_from_dict(s) for s in data.get("else_body", [])],
            line=data.get("line"),
        )


@dataclass(slots=True)
class IRCaseBranch:
    """Single CASE branch with selectors and body."""

    selectors: list[dict[str, Any]] = field(default_factory=list)
    body: list[IRStmt] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "selectors": [dict(sel) for sel in self.selectors],
            "body": [s.to_dict() for s in self.body],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRCaseBranch:
        return cls(
            selectors=[dict(sel) for sel in data.get("selectors", [])],
            body=[ir_stmt_from_dict(s) for s in data.get("body", [])],
        )


@dataclass(slots=True)
class IRCaseStmt:
    """CASE ... OF ... ELSE ... END_CASE statement."""

    expression: IRExpr
    branches: list[IRCaseBranch] = field(default_factory=list)
    else_body: list[IRStmt] = field(default_factory=list)
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stmt_type": "case",
            "expression": self.expression.to_dict(),
            "branches": [b.to_dict() for b in self.branches],
            "else_body": [s.to_dict() for s in self.else_body],
            "line": self.line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRCaseStmt:
        return cls(
            expression=ir_expr_from_dict(data["expression"]),
            branches=[IRCaseBranch.from_dict(b) for b in data.get("branches", [])],
            else_body=[ir_stmt_from_dict(s) for s in data.get("else_body", [])],
            line=data.get("line"),
        )


@dataclass(slots=True)
class IRForStmt:
    """FOR loop statement."""

    variable: str
    start: IRExpr
    end: IRExpr
    step: IRExpr | None = None
    body: list[IRStmt] = field(default_factory=list)
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stmt_type": "for",
            "variable": self.variable,
            "start": self.start.to_dict(),
            "end": self.end.to_dict(),
            "step": self.step.to_dict() if self.step is not None else None,
            "body": [s.to_dict() for s in self.body],
            "line": self.line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRForStmt:
        return cls(
            variable=str(data["variable"]),
            start=ir_expr_from_dict(data["start"]),
            end=ir_expr_from_dict(data["end"]),
            step=ir_expr_from_dict(data["step"]) if data.get("step") is not None else None,
            body=[ir_stmt_from_dict(s) for s in data.get("body", [])],
            line=data.get("line"),
        )


@dataclass(slots=True)
class IRWhileStmt:
    """WHILE loop statement."""

    condition: IRExpr
    body: list[IRStmt] = field(default_factory=list)
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stmt_type": "while",
            "condition": self.condition.to_dict(),
            "body": [s.to_dict() for s in self.body],
            "line": self.line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRWhileStmt:
        return cls(
            condition=ir_expr_from_dict(data["condition"]),
            body=[ir_stmt_from_dict(s) for s in data.get("body", [])],
            line=data.get("line"),
        )


@dataclass(slots=True)
class IRRepeatStmt:
    """REPEAT ... UNTIL ... END_REPEAT loop statement."""

    body: list[IRStmt] = field(default_factory=list)
    until_condition: IRExpr = field(
        default_factory=lambda: IRLiteralExpr(value=True, literal_type="BOOL")
    )
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "stmt_type": "repeat",
            "body": [s.to_dict() for s in self.body],
            "until_condition": self.until_condition.to_dict(),
            "line": self.line,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IRRepeatStmt:
        return cls(
            body=[ir_stmt_from_dict(s) for s in data.get("body", [])],
            until_condition=ir_expr_from_dict(data["until_condition"]),
            line=data.get("line"),
        )


IRStmt = (
    IRAssignStmt
    | IRCallStmt
    | IRIfStmt
    | IRCaseStmt
    | IRForStmt
    | IRWhileStmt
    | IRRepeatStmt
)


def ir_stmt_from_dict(data: dict[str, Any]) -> IRStmt:
    """Deserialize an IR statement dictionary."""
    stmt_type = data.get("stmt_type")
    if stmt_type == "assign":
        return IRAssignStmt.from_dict(data)
    if stmt_type == "call":
        return IRCallStmt.from_dict(data)
    if stmt_type == "if":
        return IRIfStmt.from_dict(data)
    if stmt_type == "case":
        return IRCaseStmt.from_dict(data)
    if stmt_type == "for":
        return IRForStmt.from_dict(data)
    if stmt_type == "while":
        return IRWhileStmt.from_dict(data)
    if stmt_type == "repeat":
        return IRRepeatStmt.from_dict(data)
    raise ValueError(f"Unknown IR stmt_type: {stmt_type!r}")


@dataclass(slots=True)
class ConstructSupportIR:
    """Tracks fully supported vs partially supported constructs in lowered IR."""

    fully_supported: list[str] = field(default_factory=list)
    partially_supported: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "fully_supported": list(self.fully_supported),
            "partially_supported": list(self.partially_supported),
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ConstructSupportIR:
        return cls(
            fully_supported=[str(x) for x in data.get("fully_supported", [])],
            partially_supported=[str(x) for x in data.get("partially_supported", [])],
            notes=[str(x) for x in data.get("notes", [])],
        )


@dataclass(slots=True)
class ProgramIR:
    """Intermediate representation for a single PLC program unit."""

    name: str
    source_language: SourceLanguage
    source_path: str
    execution_order: int = 0
    variables: list[VariableIR] = field(default_factory=list)
    devices: list[DeviceIR] = field(default_factory=list)
    networks: list[NetworkIR] = field(default_factory=list)
    statements: list[IRStmt] = field(default_factory=list)
    comments: list[str] = field(default_factory=list)
    construct_support: ConstructSupportIR | None = None
    compiled: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "source_language": self.source_language.value,
            "source_path": self.source_path,
            "execution_order": self.execution_order,
            "compiled": self.compiled,
            "variables": [v.to_dict() for v in self.variables],
            "devices": [d.to_dict() for d in self.devices],
            "networks": [n.to_dict() for n in self.networks],
            "statements": [s.to_dict() for s in self.statements],
            "comments": list(self.comments),
            "construct_support": (
                self.construct_support.to_dict()
                if self.construct_support is not None
                else None
            ),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProgramIR:
        raw_support = data.get("construct_support")
        return cls(
            name=str(data["name"]),
            source_language=SourceLanguage(data["source_language"]),
            source_path=str(data["source_path"]),
            execution_order=int(data.get("execution_order", 0)),
            compiled=bool(data.get("compiled", False)),
            variables=[VariableIR.from_dict(v) for v in data.get("variables", [])],
            devices=[DeviceIR.from_dict(d) for d in data.get("devices", [])],
            networks=[NetworkIR.from_dict(n) for n in data.get("networks", [])],
            statements=[ir_stmt_from_dict(s) for s in data.get("statements", [])],
            comments=[str(c) for c in data.get("comments", [])],
            construct_support=(
                ConstructSupportIR.from_dict(raw_support)
                if isinstance(raw_support, dict)
                else None
            ),
        )


@dataclass(slots=True)
class ProjectIR:
    """Top-level IR artifact for an entire DeltaForge project."""

    schema_version: str = IR_SCHEMA_VERSION
    project_name: str = ""
    hardware_family: str = "UNKNOWN"
    hardware_model: str = "UNKNOWN"
    execution_order: list[str] = field(default_factory=list)
    variables: list[VariableIR] = field(default_factory=list)
    devices: list[DeviceIR] = field(default_factory=list)
    programs: list[ProgramIR] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "project_name": self.project_name,
            "hardware_family": self.hardware_family,
            "hardware_model": self.hardware_model,
            "execution_order": list(self.execution_order),
            "variables": [v.to_dict() for v in self.variables],
            "devices": [d.to_dict() for d in self.devices],
            "programs": [p.to_dict() for p in self.programs],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProjectIR:
        return cls(
            schema_version=str(data.get("schema_version", IR_SCHEMA_VERSION)),
            project_name=str(data.get("project_name", "")),
            hardware_family=str(data.get("hardware_family", "UNKNOWN")),
            hardware_model=str(data.get("hardware_model", "UNKNOWN")),
            execution_order=[str(x) for x in data.get("execution_order", [])],
            variables=[VariableIR.from_dict(v) for v in data.get("variables", [])],
            devices=[DeviceIR.from_dict(d) for d in data.get("devices", [])],
            programs=[ProgramIR.from_dict(p) for p in data.get("programs", [])],
        )

    @classmethod
    def from_json(cls, raw: str) -> ProjectIR:
        return cls.from_dict(json.loads(raw))

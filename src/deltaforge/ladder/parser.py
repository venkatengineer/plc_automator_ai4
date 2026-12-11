"""Lark-based Ladder Logic DSL (.ldsl) parser and topology validator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from lark import Lark, Token, Transformer, v_args
from lark.exceptions import (
    UnexpectedCharacters,
    UnexpectedEOF,
    UnexpectedInput,
    UnexpectedToken,
)

from deltaforge.ladder.ast_nodes import (
    BranchLegNode,
    BranchNode,
    CoilNode,
    CommentNode,
    ContactNode,
    CounterNode,
    InstructionNode,
    LadderNode,
    LadderParseResult,
    LadderProgramNode,
    NetworkNode,
    SourceSpan,
    TimerNode,
)
from deltaforge.models.diagnostics import Diagnostic, DiagnosticCategory, Severity


LADDER_KEYWORDS: tuple[str, ...] = (
    "PROGRAM",
    "END_PROGRAM",
    "NETWORK",
    "BRANCH",
    "NO",
    "NC",
    "OUT",
    "SET",
    "RESET",
    "TON",
    "TOF",
    "CTU",
    "CTD",
    "PRESET",
    "RESET_ON",
    "INSTR",
)

UNSUPPORTED_LADDER_CONSTRUCTS: frozenset[str] = frozenset(
    {
        "LD",
        "LDI",
        "AND",
        "ANI",
        "OR",
        "ORI",
        "MPS",
        "MRD",
        "MPP",
        "LDP",
        "LDF",
        "RST",
        "RISING",
        "FALLING",
        "JMP",
        "LBL",
        "VAR",
        "VAR_INPUT",
        "VAR_OUTPUT",
        "VAR_IN_OUT",
        "VAR_GLOBAL",
        "FUNCTION",
        "FUNCTION_BLOCK",
        "IF",
        "FOR",
        "WHILE",
        "CASE",
        "STEP",
        "TRANSITION",
    }
)

_GRAMMAR_PATH = Path(__file__).with_name("grammar.lark")


def _span_from_meta(meta: Any) -> SourceSpan:
    line = int(getattr(meta, "line", 1) or 1)
    col = int(getattr(meta, "column", 1) or 1)
    end_line = getattr(meta, "end_line", None)
    end_col = getattr(meta, "end_column", None)
    return SourceSpan(
        line=line,
        column=col,
        end_line=int(end_line) if end_line is not None else None,
        end_column=int(end_col) if end_col is not None else None,
    )


def _span_from_token(tok: Token) -> SourceSpan:
    return SourceSpan(
        line=int(tok.line or 1),
        column=int(tok.column or 1),
        end_line=int(tok.end_line) if tok.end_line is not None else None,
        end_column=int(tok.end_column) if tok.end_column is not None else None,
    )


class _LadderTransformer(Transformer):
    """Transforms a Lark parse tree into typed Ladder AST nodes."""

    def __init__(self, comments: list[CommentNode]) -> None:
        super().__init__()
        self._comments = comments

    def start(self, items: list[Any]) -> LadderProgramNode:
        return items[0]

    @v_args(meta=True)
    def program(self, meta: Any, items: list[Any]) -> LadderProgramNode:
        # [KW_PROGRAM, OPERAND(name), *networks, KW_END_PROGRAM]
        prog_name = str(items[1])
        networks = [item for item in items[2:] if isinstance(item, NetworkNode)]
        return LadderProgramNode(
            name=prog_name,
            networks=networks,
            comments=list(self._comments),
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def network(self, meta: Any, items: list[Any]) -> NetworkNode:
        # [KW_NETWORK, INT_LIT, optional STRING_LIT, *rung_items]
        index = int(str(items[1]))
        label = ""
        rest_start = 2
        if (
            len(items) > 2
            and isinstance(items[2], Token)
            and items[2].type == "STRING_LIT"
        ):
            raw_lbl = str(items[2])
            label = raw_lbl[1:-1].replace('\\"', '"')
            rest_start = 3
        elements = [item for item in items[rest_start:] if isinstance(item, LadderNode)]
        return NetworkNode(
            index=index,
            label=label,
            elements=elements,
            span=_span_from_meta(meta),
        )

    def contact_kind(self, items: list[Token]) -> str:
        return str(items[0]).lower()

    @v_args(meta=True)
    def contact(self, meta: Any, items: list[Any]) -> ContactNode:
        return ContactNode(
            kind=str(items[0]),
            operand=str(items[1]),
            span=_span_from_meta(meta),
        )

    def coil_kind(self, items: list[Token]) -> str:
        return str(items[0]).lower()

    @v_args(meta=True)
    def coil(self, meta: Any, items: list[Any]) -> CoilNode:
        return CoilNode(
            kind=str(items[0]),
            operand=str(items[1]),
            span=_span_from_meta(meta),
        )

    def timer_kind(self, items: list[Token]) -> str:
        return str(items[0]).upper()

    @v_args(meta=True)
    def timer(self, meta: Any, items: list[Any]) -> TimerNode:
        # [timer_kind, OPERAND(device), KW_PRESET, preset_val]
        preset_tok = items[3]
        preset: int | str = (
            int(str(preset_tok))
            if isinstance(preset_tok, Token) and preset_tok.type == "INT_LIT"
            else str(preset_tok)
        )
        return TimerNode(
            timer_type=str(items[0]),
            device=str(items[1]),
            preset=preset,
            span=_span_from_meta(meta),
        )

    def counter_kind(self, items: list[Token]) -> str:
        return str(items[0]).upper()

    @v_args(meta=True)
    def counter(self, meta: Any, items: list[Any]) -> CounterNode:
        # [counter_kind, OPERAND(device), KW_PRESET, preset_val, (KW_RESET, OPERAND)?]
        preset_tok = items[3]
        preset: int | str = (
            int(str(preset_tok))
            if isinstance(preset_tok, Token) and preset_tok.type == "INT_LIT"
            else str(preset_tok)
        )
        reset_op = str(items[5]) if len(items) >= 6 else None
        return CounterNode(
            counter_type=str(items[0]),
            device=str(items[1]),
            preset=preset,
            reset_operand=reset_op,
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def instruction(self, meta: Any, items: list[Any]) -> InstructionNode:
        # [KW_INSTR, OPERAND(mnemonic), *instr_args]
        mnemonic = str(items[1]).upper()
        operands = [str(arg) for arg in items[2:]]
        return InstructionNode(
            mnemonic=mnemonic,
            operands=operands,
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def branch(self, meta: Any, items: list[Any]) -> BranchNode:
        legs = [item for item in items if isinstance(item, BranchLegNode)]
        return BranchNode(legs=legs, span=_span_from_meta(meta))

    @v_args(meta=True)
    def branch_leg(self, meta: Any, items: list[Any]) -> BranchLegNode:
        elements = [item for item in items if isinstance(item, LadderNode)]
        return BranchLegNode(elements=elements, span=_span_from_meta(meta))


class LadderParser:
    """Parser and topology validator for the DeltaForge Ladder Logic DSL (.ldsl)."""

    def __init__(self) -> None:
        grammar_text = _GRAMMAR_PATH.read_text(encoding="utf-8")
        self._active_comments: list[CommentNode] | None = None

        def _on_comment(tok: Token) -> None:
            if self._active_comments is not None:
                self._active_comments.append(
                    CommentNode(text=str(tok), span=_span_from_token(tok))
                )

        self._parser = Lark(
            grammar_text,
            parser="earley",
            lexer="basic",
            propagate_positions=True,
            lexer_callbacks={
                "HASH_COMMENT": _on_comment,
                "SLASH_COMMENT": _on_comment,
            },
        )

    def parse(
        self, source: str, *, file_path: str | None = None
    ) -> LadderParseResult:
        """Parse .ldsl source text into an AST and structured diagnostics."""
        comments: list[CommentNode] = []

        if not source.strip():
            return LadderParseResult(
                program=None,
                diagnostics=[
                    Diagnostic(
                        code="DF-SYN-101",
                        message="Ladder DSL file is empty; expected PROGRAM ... END_PROGRAM.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.SYNTAX,
                        file=file_path,
                        line=1,
                        column=1,
                    )
                ],
                comments=[],
            )

        self._active_comments = comments
        try:
            tree = self._parser.parse(source)
        except UnexpectedEOF as exc:
            unsupported = self._find_unsupported_construct(source, file_path)
            return LadderParseResult(
                program=None,
                diagnostics=[
                    unsupported or self._diagnose_eof(exc, source, file_path)
                ],
                comments=comments,
            )
        except UnexpectedToken as exc:
            unsupported = self._find_unsupported_construct(source, file_path)
            return LadderParseResult(
                program=None,
                diagnostics=[
                    unsupported
                    or self._diagnose_unexpected_token(exc, source, file_path)
                ],
                comments=comments,
            )
        except UnexpectedCharacters as exc:
            unsupported = self._find_unsupported_construct(source, file_path)
            return LadderParseResult(
                program=None,
                diagnostics=[
                    unsupported
                    or self._diagnose_unexpected_chars(exc, source, file_path)
                ],
                comments=comments,
            )
        except UnexpectedInput as exc:
            return LadderParseResult(
                program=None,
                diagnostics=[
                    Diagnostic(
                        code="DF-SYN-102",
                        message=f"Syntax error in Ladder DSL: {exc}",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.SYNTAX,
                        file=file_path,
                        line=getattr(exc, "line", None),
                        column=getattr(exc, "column", None),
                    )
                ],
                comments=comments,
            )
        finally:
            self._active_comments = None

        program: LadderProgramNode = _LadderTransformer(comments).transform(tree)
        diagnostics = self._validate_topology(program, file_path=file_path)
        return LadderParseResult(
            program=program,
            diagnostics=diagnostics,
            comments=comments,
        )

    def _find_unsupported_construct(
        self, source: str, file_path: str | None
    ) -> Diagnostic | None:
        try:
            for tok in self._parser.lex(source):
                if (
                    tok.type == "OPERAND"
                    and str(tok).upper() in UNSUPPORTED_LADDER_CONSTRUCTS
                ):
                    return Diagnostic(
                        code="DF-SYN-104",
                        message=(
                            f"Unsupported construct '{tok}' in Milestone 3 Ladder DSL."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.SYNTAX,
                        file=file_path,
                        line=int(tok.line or 1),
                        column=int(tok.column or 1),
                        hint="See docs/LADDER_DSL.md for supported Ladder DSL constructs.",
                    )
        except UnexpectedCharacters:
            return None
        return None

    @staticmethod
    def _diagnose_eof(
        exc: UnexpectedEOF, source: str, file_path: str | None
    ) -> Diagnostic:
        lines = source.splitlines() or [""]
        last_line = len(lines)
        last_col = len(lines[-1]) + 1
        expected = getattr(exc, "expected", set()) or set()
        if "KW_END_PROGRAM" in expected:
            return Diagnostic(
                code="DF-SYN-103",
                message="Missing 'END_PROGRAM' before end of Ladder DSL file.",
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=last_line,
                column=last_col,
                hint="Close the Ladder program with 'END_PROGRAM'.",
            )
        return Diagnostic(
            code="DF-SYN-103",
            message=(
                "Unexpected end of file in Ladder DSL "
                f"(expected {', '.join(sorted(expected)) or 'more tokens'})."
            ),
            severity=Severity.ERROR,
            category=DiagnosticCategory.SYNTAX,
            file=file_path,
            line=last_line,
            column=last_col,
        )

    @staticmethod
    def _diagnose_unexpected_token(
        exc: UnexpectedToken, _source: str, file_path: str | None
    ) -> Diagnostic:
        tok = exc.token
        tok_text = str(tok)
        upper = tok_text.upper()
        line = int(getattr(exc, "line", None) or getattr(tok, "line", 1) or 1)
        col = int(getattr(exc, "column", None) or getattr(tok, "column", 1) or 1)

        if upper in UNSUPPORTED_LADDER_CONSTRUCTS:
            return Diagnostic(
                code="DF-SYN-104",
                message=f"Unsupported construct '{tok_text}' in Milestone 3 Ladder DSL.",
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=line,
                column=col,
                hint="See docs/LADDER_DSL.md for supported Ladder DSL constructs.",
            )

        expected = sorted(getattr(exc, "expected", set()) or set())
        if str(tok.type) == "$END" and "KW_END_PROGRAM" in expected:
            return Diagnostic(
                code="DF-SYN-103",
                message="Missing 'END_PROGRAM' at end of Ladder DSL file.",
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=line,
                column=col,
                hint="Add 'END_PROGRAM' to close the PROGRAM block.",
            )

        if "OPERAND" in expected and str(tok.type) != "OPERAND":
            return Diagnostic(
                code="DF-SYN-102",
                message=(
                    f"Missing or invalid operand before '{tok_text}' at line {line}, column {col}."
                ),
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=line,
                column=col,
                hint="Expected a symbolic name or device address (e.g. StartBtn, X0, Y0).",
            )

        return Diagnostic(
            code="DF-SYN-102",
            message=f"Unexpected token '{tok_text}' at line {line}, column {col}.",
            severity=Severity.ERROR,
            category=DiagnosticCategory.SYNTAX,
            file=file_path,
            line=line,
            column=col,
            hint=(
                f"Expected one of: {', '.join(expected[:6])}" if expected else None
            ),
        )

    @staticmethod
    def _diagnose_unexpected_chars(
        exc: UnexpectedCharacters, _source: str, file_path: str | None
    ) -> Diagnostic:
        line = int(getattr(exc, "line", 1) or 1)
        col = int(getattr(exc, "column", 1) or 1)
        bad_char = getattr(exc, "char", "?")
        return Diagnostic(
            code="DF-SYN-102",
            message=f"Unexpected character {bad_char!r} at line {line}, column {col}.",
            severity=Severity.ERROR,
            category=DiagnosticCategory.SYNTAX,
            file=file_path,
            line=line,
            column=col,
        )

    def _validate_topology(
        self, program: LadderProgramNode, *, file_path: str | None
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        seen_indices: set[int] = set()

        for net in program.networks:
            if net.index in seen_indices:
                diagnostics.append(
                    Diagnostic(
                        code="DF-SYN-108",
                        message=f"Duplicate NETWORK index {net.index}.",
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.SYNTAX,
                        file=file_path,
                        line=net.span.line,
                        column=net.span.column,
                    )
                )
            seen_indices.add(net.index)

            has_output = self._validate_sequence(
                net.elements,
                file_path=file_path,
                diagnostics=diagnostics,
                allow_trailing_output_branch=True,
            )
            if not has_output:
                diagnostics.append(
                    Diagnostic(
                        code="DF-SYN-107",
                        message=(
                            f"NETWORK {net.index} has no output coil, timer, counter, "
                            "or instruction."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.SYNTAX,
                        file=file_path,
                        line=net.span.line,
                        column=net.span.column,
                        hint="Add an output element such as OUT, SET, RESET, TON, CTU, or INSTR.",
                    )
                )

        return diagnostics

    def _validate_sequence(
        self,
        elements: list[LadderNode],
        *,
        file_path: str | None,
        diagnostics: list[Diagnostic],
        allow_trailing_output_branch: bool,
    ) -> bool:
        """Validate series ordering, coil placement, and nested branches.

        Returns True if this sequence ends with or contains a valid output element.
        """
        seen_output = False
        first_output_span: SourceSpan | None = None

        for idx, elem in enumerate(elements):
            is_last = idx == len(elements) - 1

            if isinstance(elem, BranchNode):
                if len(elem.legs) < 2:
                    diagnostics.append(
                        Diagnostic(
                            code="DF-SYN-105",
                            message="Parallel BRANCH must contain at least 2 paths ('| ...').",
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.SYNTAX,
                            file=file_path,
                            line=elem.span.line,
                            column=elem.span.column,
                        )
                    )

                if seen_output:
                    diagnostics.append(
                        Diagnostic(
                            code="DF-SYN-106",
                            message=(
                                "Invalid coil placement: output element cannot precede "
                                "a parallel branch in the same series path."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.SYNTAX,
                            file=file_path,
                            line=elem.span.line,
                            column=elem.span.column,
                        )
                    )

                leg_outputs: list[bool] = []
                for leg in elem.legs:
                    if not leg.elements:
                        diagnostics.append(
                            Diagnostic(
                                code="DF-SYN-105",
                                message="Parallel BRANCH path '|' cannot be empty.",
                                severity=Severity.ERROR,
                                category=DiagnosticCategory.SYNTAX,
                                file=file_path,
                                line=leg.span.line,
                                column=leg.span.column,
                            )
                        )
                        leg_outputs.append(False)
                        continue

                    leg_has_output = self._validate_sequence(
                        leg.elements,
                        file_path=file_path,
                        diagnostics=diagnostics,
                        allow_trailing_output_branch=allow_trailing_output_branch and is_last,
                    )
                    if leg_has_output and not (allow_trailing_output_branch and is_last):
                        diagnostics.append(
                            Diagnostic(
                                code="DF-SYN-106",
                                message=(
                                    "Invalid coil placement: output coil/block cannot "
                                    "appear inside an input branch preceding downstream elements."
                                ),
                                severity=Severity.ERROR,
                                category=DiagnosticCategory.SYNTAX,
                                file=file_path,
                                line=leg.span.line,
                                column=leg.span.column,
                            )
                        )
                    leg_outputs.append(leg_has_output)

                if allow_trailing_output_branch and is_last and leg_outputs and all(leg_outputs):
                    seen_output = True
                    first_output_span = elem.span

            elif isinstance(elem, ContactNode):
                if seen_output:
                    assert first_output_span is not None
                    diagnostics.append(
                        Diagnostic(
                            code="DF-SYN-106",
                            message=(
                                f"Invalid coil placement: contact '{elem.operand}' cannot "
                                f"follow output element at line {first_output_span.line}."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.SYNTAX,
                            file=file_path,
                            line=elem.span.line,
                            column=elem.span.column,
                        )
                    )

            elif isinstance(elem, (CoilNode, TimerNode, CounterNode, InstructionNode)):
                if not seen_output:
                    seen_output = True
                    first_output_span = elem.span

        return seen_output

"""Lark-based IEC 61131-3 Structured Text parser and semantic validator."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from lark import Lark, Token, Transformer, Tree, v_args
from lark.exceptions import (
    UnexpectedCharacters,
    UnexpectedEOF,
    UnexpectedInput,
    UnexpectedToken,
)

from deltaforge.models.diagnostics import Diagnostic, DiagnosticCategory, Severity
from deltaforge.st.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    CallExpr,
    CallStmt,
    CaseBranch,
    CaseRangeSelector,
    CaseSelector,
    CaseStmt,
    CaseValueSelector,
    CommentNode,
    DataTypeRef,
    ElsifBranch,
    Expr,
    ForStmt,
    IdentifierExpr,
    IfStmt,
    LiteralExpr,
    ParenExpr,
    ParseResult,
    ProgramNode,
    RepeatStmt,
    SourceSpan,
    Stmt,
    UnaryExpr,
    VarBlock,
    VarDecl,
    WhileStmt,
)


SUPPORTED_BASIC_TYPES: frozenset[str] = frozenset(
    {
        "BOOL",
        "BYTE",
        "SINT",
        "USINT",
        "INT",
        "UINT",
        "DINT",
        "UDINT",
        "WORD",
        "DWORD",
        "REAL",
        "LREAL",
        "STRING",
    }
)

ST_KEYWORDS: tuple[str, ...] = (
    "PROGRAM",
    "END_PROGRAM",
    "VAR",
    "END_VAR",
    "IF",
    "THEN",
    "ELSIF",
    "ELSE",
    "END_IF",
    "CASE",
    "OF",
    "END_CASE",
    "FOR",
    "TO",
    "BY",
    "DO",
    "END_FOR",
    "WHILE",
    "END_WHILE",
    "REPEAT",
    "UNTIL",
    "END_REPEAT",
    "TRUE",
    "FALSE",
)

ST_OPERATORS: tuple[str, ...] = ("AND", "OR", "XOR", "NOT", "MOD")

UNSUPPORTED_IEC_CONSTRUCTS: frozenset[str] = frozenset(
    {
        "VAR_INPUT",
        "VAR_OUTPUT",
        "VAR_IN_OUT",
        "VAR_GLOBAL",
        "VAR_EXTERNAL",
        "VAR_TEMP",
        "VAR_ACCESS",
        "FUNCTION",
        "END_FUNCTION",
        "FUNCTION_BLOCK",
        "END_FUNCTION_BLOCK",
        "ARRAY",
        "STRUCT",
        "END_STRUCT",
        "TYPE",
        "END_TYPE",
        "CLASS",
        "END_CLASS",
        "METHOD",
        "END_METHOD",
        "POINTER",
        "REF_TO",
        "AT",
        "EXIT",
        "RETURN",
        "CONTINUE",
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


class _STTransformer(Transformer):
    """Transforms a Lark parse tree into typed DeltaForge ST AST nodes."""

    def __init__(self, comments: list[CommentNode]) -> None:
        super().__init__()
        self._comments = comments

    def start(self, items: list[Any]) -> ProgramNode:
        return items[0]

    @v_args(meta=True)
    def program(self, meta: Any, items: list[Any]) -> ProgramNode:
        # items: [KW_PROGRAM, IDENT, *var_blocks, *stmts, KW_END_PROGRAM, optional ';']
        prog_name = str(items[1])
        var_blocks: list[VarBlock] = []
        statements: list[Stmt] = []
        for item in items[2:]:
            if isinstance(item, VarBlock):
                var_blocks.append(item)
            elif isinstance(item, Stmt):
                statements.append(item)
        return ProgramNode(
            name=prog_name,
            var_blocks=var_blocks,
            statements=statements,
            comments=list(self._comments),
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def var_block(self, meta: Any, items: list[Any]) -> VarBlock:
        decls = [item for item in items if isinstance(item, list)]
        flat: list[VarDecl] = [d for group in decls for d in group]
        return VarBlock(
            qualifier="VAR",
            declarations=flat,
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def var_decl(self, meta: Any, items: list[Any]) -> list[VarDecl]:
        names: list[Token] = items[0]
        type_tok: Token = items[1]
        init_expr: Expr | None = items[2] if len(items) > 2 and isinstance(items[2], Expr) else None
        # Note: if ASSIGN token was retained, filter Expr
        for item in items[2:]:
            if isinstance(item, Expr):
                init_expr = item
                break
        type_ref = DataTypeRef(
            name=str(type_tok).upper(),
            span=_span_from_token(type_tok),
        )
        span = _span_from_meta(meta)
        return [
            VarDecl(
                name=str(name_tok),
                data_type=type_ref,
                initial_value=init_expr,
                span=span,
            )
            for name_tok in names
        ]

    def ident_list(self, items: list[Token]) -> list[Token]:
        return list(items)

    @v_args(meta=True)
    def assign_stmt(self, meta: Any, items: list[Any]) -> AssignStmt:
        target = str(items[0])
        value = items[-1]
        return AssignStmt(target=target, value=value, span=_span_from_meta(meta))

    @v_args(meta=True)
    def call_stmt(self, meta: Any, items: list[Any]) -> CallStmt:
        return CallStmt(call=items[0], span=_span_from_meta(meta))

    @v_args(meta=True)
    def if_stmt(self, meta: Any, items: list[Any]) -> IfStmt:
        # KW_IF expr KW_THEN stmt* elsif_branch* else_clause? KW_END_IF
        condition = items[1]
        then_body: list[Stmt] = []
        elsifs: list[ElsifBranch] = []
        else_body: list[Stmt] = []
        for item in items[2:]:
            if isinstance(item, Stmt):
                then_body.append(item)
            elif isinstance(item, ElsifBranch):
                elsifs.append(item)
            elif isinstance(item, tuple) and item[0] == "ELSE":
                else_body = item[1]
        return IfStmt(
            condition=condition,
            then_body=then_body,
            elsifs=elsifs,
            else_body=else_body,
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def elsif_branch(self, meta: Any, items: list[Any]) -> ElsifBranch:
        condition = items[1]
        body = [item for item in items[2:] if isinstance(item, Stmt)]
        return ElsifBranch(
            condition=condition, body=body, span=_span_from_meta(meta)
        )

    def else_clause(self, items: list[Any]) -> tuple[str, list[Stmt]]:
        return ("ELSE", [item for item in items if isinstance(item, Stmt)])

    @v_args(meta=True)
    def case_stmt(self, meta: Any, items: list[Any]) -> CaseStmt:
        expr = items[1]
        branches: list[CaseBranch] = []
        else_body: list[Stmt] = []
        for item in items[2:]:
            if isinstance(item, CaseBranch):
                branches.append(item)
            elif isinstance(item, tuple) and item[0] == "ELSE":
                else_body = item[1]
        return CaseStmt(
            expression=expr,
            branches=branches,
            else_body=else_body,
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def case_branch(self, meta: Any, items: list[Any]) -> CaseBranch:
        selectors: list[CaseSelector] = items[0]
        body = [item for item in items[1:] if isinstance(item, Stmt)]
        return CaseBranch(
            selectors=selectors, body=body, span=_span_from_meta(meta)
        )

    def case_selector_list(self, items: list[CaseSelector]) -> list[CaseSelector]:
        return list(items)

    @v_args(meta=True)
    def case_range(self, meta: Any, items: list[Any]) -> CaseRangeSelector:
        return CaseRangeSelector(
            start=int(items[0]), end=int(items[2]), span=_span_from_meta(meta)
        )

    @v_args(meta=True)
    def case_value(self, meta: Any, items: list[Any]) -> CaseValueSelector:
        return CaseValueSelector(value=int(items[0]), span=_span_from_meta(meta))

    @v_args(meta=True)
    def case_ident(self, meta: Any, items: list[Any]) -> CaseValueSelector:
        return CaseValueSelector(value=str(items[0]), span=_span_from_meta(meta))

    def neg_int(self, items: list[Token]) -> int:
        return -int(str(items[-1]).replace("_", ""))

    def pos_int(self, items: list[Token]) -> int:
        return int(str(items[-1]).replace("_", ""))

    @v_args(meta=True)
    def for_stmt(self, meta: Any, items: list[Any]) -> ForStmt:
        # KW_FOR IDENT ASSIGN expr KW_TO expr (KW_BY expr)? KW_DO stmt* KW_END_FOR
        var_name = str(items[1])
        start_expr = items[3]
        end_expr = items[5]
        step_expr: Expr | None = None
        body: list[Stmt] = []
        idx = 6
        if idx < len(items) and isinstance(items[idx], Token) and items[idx].type == "KW_BY":
            step_expr = items[idx + 1]
            idx += 2
        for item in items[idx:]:
            if isinstance(item, Stmt):
                body.append(item)
        return ForStmt(
            variable=var_name,
            start=start_expr,
            end=end_expr,
            step=step_expr,
            body=body,
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def while_stmt(self, meta: Any, items: list[Any]) -> WhileStmt:
        condition = items[1]
        body = [item for item in items[2:] if isinstance(item, Stmt)]
        return WhileStmt(
            condition=condition, body=body, span=_span_from_meta(meta)
        )

    @v_args(meta=True)
    def repeat_stmt(self, meta: Any, items: list[Any]) -> RepeatStmt:
        body: list[Stmt] = []
        until_cond: Expr | None = None
        for idx, item in enumerate(items[1:], start=1):
            if isinstance(item, Token) and item.type == "KW_UNTIL":
                until_cond = items[idx + 1]
                break
            if isinstance(item, Stmt):
                body.append(item)
        assert until_cond is not None
        return RepeatStmt(
            body=body, until_condition=until_cond, span=_span_from_meta(meta)
        )

    def add_op(self, items: list[Token]) -> str:
        return str(items[0])

    def mul_op(self, items: list[Token]) -> str:
        return str(items[0]).upper()

    @v_args(meta=True)
    def bin_op(self, meta: Any, items: list[Any]) -> BinaryExpr:
        left, op_tok, right = items[0], items[1], items[2]
        return BinaryExpr(
            op=str(op_tok).upper(),
            left=left,
            right=right,
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def unary_not(self, meta: Any, items: list[Any]) -> UnaryExpr:
        return UnaryExpr(op="NOT", operand=items[1], span=_span_from_meta(meta))

    @v_args(meta=True)
    def unary_minus(self, meta: Any, items: list[Any]) -> UnaryExpr:
        return UnaryExpr(op="-", operand=items[1], span=_span_from_meta(meta))

    @v_args(meta=True)
    def unary_plus(self, meta: Any, items: list[Any]) -> UnaryExpr:
        return UnaryExpr(op="+", operand=items[1], span=_span_from_meta(meta))

    @v_args(meta=True)
    def paren_expr(self, meta: Any, items: list[Any]) -> ParenExpr:
        return ParenExpr(inner=items[0], span=_span_from_meta(meta))

    @v_args(meta=True)
    def call_expr(self, meta: Any, items: list[Any]) -> CallExpr:
        callee = str(items[0])
        args = items[1] if len(items) > 1 and isinstance(items[1], list) else []
        return CallExpr(
            callee=callee, arguments=args, span=_span_from_meta(meta)
        )

    def arg_list(self, items: list[Expr]) -> list[Expr]:
        return list(items)

    @v_args(meta=True)
    def var_ref(self, meta: Any, items: list[Token]) -> IdentifierExpr:
        return IdentifierExpr(name=str(items[0]), span=_span_from_meta(meta))

    @v_args(meta=True)
    def bool_true(self, meta: Any, _items: list[Any]) -> LiteralExpr:
        return LiteralExpr(
            value=True, literal_type="BOOL", span=_span_from_meta(meta)
        )

    @v_args(meta=True)
    def bool_false(self, meta: Any, _items: list[Any]) -> LiteralExpr:
        return LiteralExpr(
            value=False, literal_type="BOOL", span=_span_from_meta(meta)
        )

    @v_args(meta=True)
    def int_lit(self, meta: Any, items: list[Token]) -> LiteralExpr:
        raw = str(items[0]).replace("_", "")
        return LiteralExpr(
            value=int(raw), literal_type="INT", span=_span_from_meta(meta)
        )

    @v_args(meta=True)
    def real_lit(self, meta: Any, items: list[Token]) -> LiteralExpr:
        return LiteralExpr(
            value=float(str(items[0])),
            literal_type="REAL",
            span=_span_from_meta(meta),
        )

    @v_args(meta=True)
    def string_lit(self, meta: Any, items: list[Token]) -> LiteralExpr:
        raw = str(items[0])
        inner = raw[1:-1].replace("$'", "'")
        return LiteralExpr(
            value=inner, literal_type="STRING", span=_span_from_meta(meta)
        )


class STParser:
    """Parser and semantic validator for the DeltaForge Structured Text subset."""

    def __init__(self) -> None:
        grammar_text = _GRAMMAR_PATH.read_text(encoding="utf-8")
        self._active_comments: list[CommentNode] | None = None

        def _on_comment(tok: Token) -> None:
            if self._active_comments is not None:
                self._active_comments.append(
                    CommentNode(text=str(tok), span=_span_from_token(tok))
                )

        # Earley cleanly handles CASE branch identifier vs assignment lookahead
        # without restricting valid IEC 61131-3 ST syntax.
        self._parser = Lark(
            grammar_text,
            parser="earley",
            lexer="basic",
            propagate_positions=True,
            lexer_callbacks={
                "BLOCK_COMMENT": _on_comment,
                "LINE_COMMENT": _on_comment,
            },
        )

    def parse(
        self, source: str, *, file_path: str | None = None
    ) -> ParseResult:
        """Parse ST source text into an AST and structured syntax diagnostics."""
        comments: list[CommentNode] = []

        if not source.strip():
            return ParseResult(
                program=None,
                diagnostics=[
                    Diagnostic(
                        code="DF-SYN-001",
                        message="Structured Text file is empty; expected PROGRAM ... END_PROGRAM.",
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
            return ParseResult(
                program=None,
                diagnostics=[
                    unsupported or self._diagnose_eof(exc, source, file_path),
                ],
                comments=comments,
            )
        except UnexpectedToken as exc:
            unsupported = self._find_unsupported_construct(source, file_path)
            return ParseResult(
                program=None,
                diagnostics=[
                    unsupported
                    or self._diagnose_unexpected_token(exc, source, file_path),
                ],
                comments=comments,
            )
        except UnexpectedCharacters as exc:
            unsupported = self._find_unsupported_construct(source, file_path)
            return ParseResult(
                program=None,
                diagnostics=[
                    unsupported
                    or self._diagnose_unexpected_chars(exc, source, file_path),
                ],
                comments=comments,
            )
        except UnexpectedInput as exc:
            return ParseResult(
                program=None,
                diagnostics=[
                    Diagnostic(
                        code="DF-SYN-002",
                        message=f"Syntax error in Structured Text: {exc}",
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

        program: ProgramNode = _STTransformer(comments).transform(tree)
        diagnostics = self._validate_semantics(program, file_path=file_path)
        return ParseResult(
            program=program,
            diagnostics=diagnostics,
            comments=comments,
        )

    def _find_unsupported_construct(
        self, source: str, file_path: str | None
    ) -> Diagnostic | None:
        try:
            for tok in self._parser.lex(source):
                if tok.type == "IDENT" and str(tok).upper() in UNSUPPORTED_IEC_CONSTRUCTS:
                    return Diagnostic(
                        code="DF-SYN-004",
                        message=(
                            f"Unsupported IEC 61131-3 construct '{tok}' in "
                            "Milestone 2 ST subset."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.SYNTAX,
                        file=file_path,
                        line=int(tok.line or 1),
                        column=int(tok.column or 1),
                        hint=(
                            "Milestone 2 supports PROGRAM ... END_PROGRAM with "
                            "VAR ... END_VAR and basic types."
                        ),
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
                code="DF-SYN-003",
                message="Missing 'END_PROGRAM' before end of file.",
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=last_line,
                column=last_col,
                hint="Close the program unit with 'END_PROGRAM'.",
            )
        if "KW_END_VAR" in expected:
            return Diagnostic(
                code="DF-SYN-003",
                message="Missing 'END_VAR' before end of file.",
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=last_line,
                column=last_col,
            )
        return Diagnostic(
            code="DF-SYN-003",
            message=f"Unexpected end of file while parsing Structured Text (expected {', '.join(sorted(expected)) or 'more tokens'}).",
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

        if upper in UNSUPPORTED_IEC_CONSTRUCTS:
            return Diagnostic(
                code="DF-SYN-004",
                message=(
                    f"Unsupported IEC 61131-3 construct '{tok_text}' in Milestone 2 ST subset."
                ),
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=line,
                column=col,
                hint="Milestone 2 supports PROGRAM ... END_PROGRAM with VAR ... END_VAR and basic types.",
            )

        if str(tok.type) == "$END":
            expected = getattr(exc, "expected", set()) or set()
            if "KW_END_PROGRAM" in expected:
                return Diagnostic(
                    code="DF-SYN-003",
                    message="Missing 'END_PROGRAM' at end of file.",
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.SYNTAX,
                    file=file_path,
                    line=line,
                    column=col,
                    hint="Add 'END_PROGRAM' to close the PROGRAM block.",
                )
            return Diagnostic(
                code="DF-SYN-003",
                message="Unexpected end of file in Structured Text program.",
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=line,
                column=col,
            )

        expected = sorted(getattr(exc, "expected", set()) or set())
        exp_hint = (
            f"Expected one of: {', '.join(expected[:6])}" if expected else None
        )
        return Diagnostic(
            code="DF-SYN-002",
            message=f"Unexpected token '{tok_text}' at line {line}, column {col}.",
            severity=Severity.ERROR,
            category=DiagnosticCategory.SYNTAX,
            file=file_path,
            line=line,
            column=col,
            hint=exp_hint,
        )

    @staticmethod
    def _diagnose_unexpected_chars(
        exc: UnexpectedCharacters, source: str, file_path: str | None
    ) -> Diagnostic:
        line = int(getattr(exc, "line", 1) or 1)
        col = int(getattr(exc, "column", 1) or 1)
        bad_char = getattr(exc, "char", "?")
        # Detect unclosed block comment or direct physical address %IX0.0
        line_text = ""
        lines = source.splitlines()
        if 1 <= line <= len(lines):
            line_text = lines[line - 1]
        if bad_char == "%" and re.search(r"%[IQM][XBWDL]?\d+", line_text):
            return Diagnostic(
                code="DF-SYN-004",
                message="Direct IEC hardware addressing ('%...') is not supported in Milestone 2.",
                severity=Severity.ERROR,
                category=DiagnosticCategory.SYNTAX,
                file=file_path,
                line=line,
                column=col,
                hint="Declare symbolic variables in VAR ... END_VAR and map devices in variables/symbols.json.",
            )
        return Diagnostic(
            code="DF-SYN-002",
            message=f"Unexpected character {bad_char!r} at line {line}, column {col}.",
            severity=Severity.ERROR,
            category=DiagnosticCategory.SYNTAX,
            file=file_path,
            line=line,
            column=col,
        )

    def _validate_semantics(
        self, program: ProgramNode, *, file_path: str | None
    ) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        seen_vars: set[str] = set()

        for block in program.var_blocks:
            for decl in block.declarations:
                key = decl.name.lower()
                if key in seen_vars:
                    diagnostics.append(
                        Diagnostic(
                            code="DF-SYN-005",
                            message=f"Duplicate variable declaration '{decl.name}'.",
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.SYNTAX,
                            file=file_path,
                            line=decl.span.line,
                            column=decl.span.column,
                        )
                    )
                seen_vars.add(key)

                if decl.data_type.name not in SUPPORTED_BASIC_TYPES:
                    diagnostics.append(
                        Diagnostic(
                            code="DF-SYN-006",
                            message=(
                                f"Unsupported data type '{decl.data_type.name}' for "
                                f"variable '{decl.name}'."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.SYNTAX,
                            file=file_path,
                            line=decl.data_type.span.line,
                            column=decl.data_type.span.column,
                            hint=f"Supported basic types: {', '.join(sorted(SUPPORTED_BASIC_TYPES))}.",
                        )
                    )

        return diagnostics

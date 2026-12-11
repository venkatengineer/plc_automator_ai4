"""Lower Structured Text (ST) AST nodes into DeltaForge shared IR."""

from __future__ import annotations

from typing import Any

from deltaforge.models.ir import (
    ConstructSupportIR,
    IRAssignStmt,
    IRBinaryExpr,
    IRCallExpr,
    IRCallStmt,
    IRCaseBranch,
    IRCaseStmt,
    IRExpr,
    IRForStmt,
    IRIdentifierExpr,
    IRIfBranch,
    IRIfStmt,
    IRLiteralExpr,
    IRRepeatStmt,
    IRStmt,
    IRUnaryExpr,
    IRWhileStmt,
    ProgramIR,
    SourceLanguage,
    VariableIR,
)
from deltaforge.st.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    CallExpr,
    CallStmt,
    CaseRangeSelector,
    CaseStmt,
    CaseValueSelector,
    Expr,
    ForStmt,
    IdentifierExpr,
    IfStmt,
    LiteralExpr,
    ParenExpr,
    ProgramNode,
    RepeatStmt,
    Stmt,
    UnaryExpr,
    WhileStmt,
)


class STToIRLowerer:
    """Converts a validated ST ProgramNode AST into ProgramIR."""

    def lower_program(
        self,
        program: ProgramNode,
        *,
        source_path: str,
        execution_order: int = 0,
    ) -> ProgramIR:
        """Lower an ST ProgramNode AST into a JSON-serializable ProgramIR."""
        supported: set[str] = {"program"}
        partially_supported: set[str] = set()
        notes: list[str] = []

        variables: list[VariableIR] = []
        for block in program.var_blocks:
            supported.add("var_block")
            for decl in block.declarations:
                init_val = self._eval_initial_value(decl.initial_value)
                variables.append(
                    VariableIR(
                        name=decl.name,
                        data_type=decl.data_type.name,
                        initial_value=init_val,
                        device=None,
                        scope="LOCAL",
                    )
                )

        statements = [
            self._lower_stmt(stmt, supported, partially_supported)
            for stmt in program.statements
        ]

        if partially_supported:
            notes.append(
                "Function calls are preserved syntactically as IRCallExpr/IRCallStmt; "
                "Delta PLC standard library and hardware availability are verified in Milestone 5."
            )

        return ProgramIR(
            name=program.name,
            source_language=SourceLanguage.ST,
            source_path=source_path,
            execution_order=execution_order,
            variables=variables,
            devices=[],
            networks=[],
            statements=statements,
            comments=[c.text for c in program.comments],
            construct_support=ConstructSupportIR(
                fully_supported=sorted(supported),
                partially_supported=sorted(partially_supported),
                notes=notes,
            ),
            compiled=True,
        )

    def _eval_initial_value(self, expr: Expr | None) -> Any:
        if expr is None:
            return None
        if isinstance(expr, LiteralExpr):
            return expr.value
        if isinstance(expr, UnaryExpr) and isinstance(expr.operand, LiteralExpr):
            val = expr.operand.value
            if expr.op == "-" and isinstance(val, (int, float)) and not isinstance(val, bool):
                return -val
            if expr.op == "+" and isinstance(val, (int, float)) and not isinstance(val, bool):
                return val
            if expr.op == "NOT" and isinstance(val, bool):
                return not val
        return self._lower_expr(expr, set(), set()).to_dict()

    def _lower_stmt(
        self,
        stmt: Stmt,
        supported: set[str],
        partially_supported: set[str],
    ) -> IRStmt:
        if isinstance(stmt, AssignStmt):
            supported.add("assignment")
            return IRAssignStmt(
                target=stmt.target,
                value=self._lower_expr(stmt.value, supported, partially_supported),
                line=stmt.span.line,
            )

        if isinstance(stmt, CallStmt):
            partially_supported.add(f"call:{stmt.call.callee}")
            return IRCallStmt(
                callee=stmt.call.callee,
                arguments=[
                    self._lower_expr(arg, supported, partially_supported)
                    for arg in stmt.call.arguments
                ],
                line=stmt.span.line,
            )

        if isinstance(stmt, IfStmt):
            supported.add("if_statement")
            branches = [
                IRIfBranch(
                    condition=self._lower_expr(
                        stmt.condition, supported, partially_supported
                    ),
                    body=[
                        self._lower_stmt(s, supported, partially_supported)
                        for s in stmt.then_body
                    ],
                )
            ]
            for elsif in stmt.elsifs:
                supported.add("elsif_branch")
                branches.append(
                    IRIfBranch(
                        condition=self._lower_expr(
                            elsif.condition, supported, partially_supported
                        ),
                        body=[
                            self._lower_stmt(s, supported, partially_supported)
                            for s in elsif.body
                        ],
                    )
                )
            else_body = [
                self._lower_stmt(s, supported, partially_supported)
                for s in stmt.else_body
            ]
            if else_body:
                supported.add("else_branch")
            return IRIfStmt(
                branches=branches,
                else_body=else_body,
                line=stmt.span.line,
            )

        if isinstance(stmt, CaseStmt):
            supported.add("case_statement")
            branches: list[IRCaseBranch] = []
            for br in stmt.branches:
                selectors: list[dict[str, Any]] = []
                for sel in br.selectors:
                    if isinstance(sel, CaseValueSelector):
                        selectors.append({"kind": "value", "value": sel.value})
                    elif isinstance(sel, CaseRangeSelector):
                        selectors.append(
                            {"kind": "range", "start": sel.start, "end": sel.end}
                        )
                branches.append(
                    IRCaseBranch(
                        selectors=selectors,
                        body=[
                            self._lower_stmt(s, supported, partially_supported)
                            for s in br.body
                        ],
                    )
                )
            else_body = [
                self._lower_stmt(s, supported, partially_supported)
                for s in stmt.else_body
            ]
            return IRCaseStmt(
                expression=self._lower_expr(
                    stmt.expression, supported, partially_supported
                ),
                branches=branches,
                else_body=else_body,
                line=stmt.span.line,
            )

        if isinstance(stmt, ForStmt):
            supported.add("for_loop")
            return IRForStmt(
                variable=stmt.variable,
                start=self._lower_expr(stmt.start, supported, partially_supported),
                end=self._lower_expr(stmt.end, supported, partially_supported),
                step=(
                    self._lower_expr(stmt.step, supported, partially_supported)
                    if stmt.step is not None
                    else None
                ),
                body=[
                    self._lower_stmt(s, supported, partially_supported)
                    for s in stmt.body
                ],
                line=stmt.span.line,
            )

        if isinstance(stmt, WhileStmt):
            supported.add("while_loop")
            return IRWhileStmt(
                condition=self._lower_expr(
                    stmt.condition, supported, partially_supported
                ),
                body=[
                    self._lower_stmt(s, supported, partially_supported)
                    for s in stmt.body
                ],
                line=stmt.span.line,
            )

        if isinstance(stmt, RepeatStmt):
            supported.add("repeat_loop")
            return IRRepeatStmt(
                body=[
                    self._lower_stmt(s, supported, partially_supported)
                    for s in stmt.body
                ],
                until_condition=self._lower_expr(
                    stmt.until_condition, supported, partially_supported
                ),
                line=stmt.span.line,
            )

        raise TypeError(f"Unsupported ST statement node: {type(stmt).__name__}")

    def _lower_expr(
        self,
        expr: Expr,
        supported: set[str],
        partially_supported: set[str],
    ) -> IRExpr:
        if isinstance(expr, ParenExpr):
            supported.add("parenthesized_expr")
            return self._lower_expr(expr.inner, supported, partially_supported)
        if isinstance(expr, LiteralExpr):
            return IRLiteralExpr(value=expr.value, literal_type=expr.literal_type)
        if isinstance(expr, IdentifierExpr):
            return IRIdentifierExpr(name=expr.name)
        if isinstance(expr, UnaryExpr):
            supported.add(f"unary_{expr.op}")
            return IRUnaryExpr(
                op=expr.op,
                operand=self._lower_expr(expr.operand, supported, partially_supported),
            )
        if isinstance(expr, BinaryExpr):
            supported.add(f"binary_{expr.op}")
            return IRBinaryExpr(
                op=expr.op,
                left=self._lower_expr(expr.left, supported, partially_supported),
                right=self._lower_expr(expr.right, supported, partially_supported),
            )
        if isinstance(expr, CallExpr):
            partially_supported.add(f"call:{expr.callee}")
            return IRCallExpr(
                callee=expr.callee,
                arguments=[
                    self._lower_expr(arg, supported, partially_supported)
                    for arg in expr.arguments
                ],
            )
        raise TypeError(f"Unsupported ST expression node: {type(expr).__name__}")

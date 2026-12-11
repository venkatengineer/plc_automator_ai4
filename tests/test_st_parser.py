"""Unit tests for the Structured Text (ST) Lark parser and AST."""

from deltaforge.models.diagnostics import DiagnosticCategory, Severity
from deltaforge.st.ast_nodes import (
    AssignStmt,
    BinaryExpr,
    CallStmt,
    CaseRangeSelector,
    CaseStmt,
    CaseValueSelector,
    ForStmt,
    IfStmt,
    LiteralExpr,
    ParenExpr,
    RepeatStmt,
    UnaryExpr,
    WhileStmt,
)
from deltaforge.st.parser import STParser


def test_valid_program_declaration_and_comments() -> None:
    src = """
    (* Header multi-line
       comment *)
    PROGRAM MainCtrl
    // Line comment
    VAR
    END_VAR
    END_PROGRAM
    """
    res = STParser().parse(src, file_path="programs/main.st")
    assert res.success is True
    assert res.program is not None
    assert res.program.name == "MainCtrl"
    assert len(res.comments) == 2
    assert "Header multi-line" in res.comments[0].text
    assert "// Line comment" in res.comments[1].text


def test_variable_declarations_and_types() -> None:
    src = """
    PROGRAM VarsDemo
    VAR
        RunCmd, FaultLatch : BOOL := FALSE;
        StepIndex : INT := 0;
        TotalParts : DINT := 1000;
        SpeedSet : REAL := 42.5;
        StatusMsg : STRING := 'READY';
    END_VAR
    END_PROGRAM
    """
    res = STParser().parse(src, file_path="programs/vars.st")
    assert res.success is True
    assert res.program is not None
    decls = res.program.var_blocks[0].declarations
    assert [(d.name, d.data_type.name) for d in decls] == [
        ("RunCmd", "BOOL"),
        ("FaultLatch", "BOOL"),
        ("StepIndex", "INT"),
        ("TotalParts", "DINT"),
        ("SpeedSet", "REAL"),
        ("StatusMsg", "STRING"),
    ]
    assert isinstance(decls[0].initial_value, LiteralExpr)
    assert decls[0].initial_value.value is False
    assert isinstance(decls[4].initial_value, LiteralExpr)
    assert decls[4].initial_value.value == 42.5


def test_boolean_and_arithmetic_expressions() -> None:
    src = """
    PROGRAM ExprDemo
    VAR
        OrderCount : INT := 0;
        EnableOut, Ready, Fault, Bypass : BOOL;
        Scaled : REAL;
    END_VAR
    EnableOut := (Ready AND NOT Fault) OR (Bypass XOR TRUE);
    OrderCount := (OrderCount + 2) * 3 - (10 MOD 4);
    Scaled := -1.5 + 2.5 / 0.5;
    END_PROGRAM
    """
    res = STParser().parse(src)
    assert res.success is True
    assert res.program is not None
    stmts = res.program.statements
    assert len(stmts) == 3
    assert isinstance(stmts[0], AssignStmt)
    assert stmts[0].target == "EnableOut"
    assert isinstance(stmts[0].value, BinaryExpr)
    assert stmts[0].value.op == "OR"
    assert isinstance(stmts[0].value.left, ParenExpr)
    assert isinstance(stmts[1], AssignStmt)
    assert stmts[1].target == "OrderCount"
    assert isinstance(stmts[2], AssignStmt)
    assert isinstance(stmts[2].value, BinaryExpr)
    assert isinstance(stmts[2].value.left, UnaryExpr)
    assert stmts[2].value.left.op == "-"


def test_if_elsif_else_statements() -> None:
    src = """
    PROGRAM CondDemo
    VAR
        Temp : INT := 25;
        Mode : INT := 0;
    END_VAR
    IF Temp > 80 THEN
        Mode := 3;
    ELSIF Temp >= 50 THEN
        Mode := 2;
    ELSIF Temp >= 20 THEN
        Mode := 1;
    ELSE
        Mode := 0;
    END_IF;
    END_PROGRAM
    """
    res = STParser().parse(src)
    assert res.success is True
    assert res.program is not None
    if_stmt = res.program.statements[0]
    assert isinstance(if_stmt, IfStmt)
    assert len(if_stmt.then_body) == 1
    assert len(if_stmt.elsifs) == 2
    assert len(if_stmt.else_body) == 1


def test_case_statement_with_values_ranges_and_else() -> None:
    src = """
    PROGRAM CaseDemo
    VAR
        State : INT := 1;
        OutputCode : INT := 0;
    END_VAR
    CASE State OF
        0:
            OutputCode := 10;
        1, 2:
            OutputCode := 20;
        3..5:
            OutputCode := 30;
        ELSE
            OutputCode := -1;
    END_CASE;
    END_PROGRAM
    """
    res = STParser().parse(src)
    assert res.success is True
    assert res.program is not None
    case_stmt = res.program.statements[0]
    assert isinstance(case_stmt, CaseStmt)
    assert len(case_stmt.branches) == 3
    assert isinstance(case_stmt.branches[0].selectors[0], CaseValueSelector)
    assert len(case_stmt.branches[1].selectors) == 2
    assert isinstance(case_stmt.branches[2].selectors[0], CaseRangeSelector)
    assert case_stmt.branches[2].selectors[0].start == 3
    assert case_stmt.branches[2].selectors[0].end == 5
    assert len(case_stmt.else_body) == 1


def test_for_while_and_repeat_loops() -> None:
    src = """
    PROGRAM LoopDemo
    VAR
        i, acc : INT := 0;
        done : BOOL := FALSE;
    END_VAR
    FOR i := 1 TO 10 BY 2 DO
        acc := acc + i;
    END_FOR;
    WHILE acc > 0 DO
        acc := acc - 1;
    END_WHILE;
    REPEAT
        acc := acc + 1;
        CheckDone(acc);
    UNTIL acc >= 5
    END_REPEAT;
    END_PROGRAM
    """
    res = STParser().parse(src)
    assert res.success is True
    assert res.program is not None
    stmts = res.program.statements
    assert isinstance(stmts[0], ForStmt)
    assert stmts[0].step is not None
    assert isinstance(stmts[1], WhileStmt)
    assert isinstance(stmts[2], RepeatStmt)
    assert isinstance(stmts[2].body[1], CallStmt)


def test_missing_end_program_reports_exact_location() -> None:
    src = """PROGRAM Broken
VAR
    x : BOOL;
END_VAR
x := TRUE;
"""
    res = STParser().parse(src, file_path="programs/broken.st")
    assert res.success is False
    assert len(res.diagnostics) >= 1
    diag = res.diagnostics[0]
    assert diag.severity == Severity.ERROR
    assert diag.category == DiagnosticCategory.SYNTAX
    assert diag.code == "DF-SYN-003"
    assert diag.file == "programs/broken.st"
    assert diag.line is not None and diag.line >= 5
    assert "END_PROGRAM" in diag.message


def test_invalid_variable_declarations_and_unsupported_constructs() -> None:
    # Duplicate declaration + unsupported data type
    src_dup = """
    PROGRAM BadVars
    VAR
        Flag : BOOL;
        Flag : INT;
        Timer1 : TON;
    END_VAR
    END_PROGRAM
    """
    res_dup = STParser().parse(src_dup, file_path="programs/bad_vars.st")
    assert res_dup.success is False
    codes = {d.code for d in res_dup.diagnostics}
    assert "DF-SYN-005" in codes
    assert "DF-SYN-006" in codes

    # Unsupported VAR_INPUT and ARRAY
    src_var_in = """
    PROGRAM UnsupportedBlock
    VAR_INPUT
        In1 : BOOL;
    END_VAR
    END_PROGRAM
    """
    res_var_in = STParser().parse(src_var_in, file_path="programs/u1.st")
    assert res_var_in.success is False
    assert res_var_in.diagnostics[0].code == "DF-SYN-004"

    src_arr = """
    PROGRAM UnsupportedArray
    VAR
        Buf : ARRAY [0..3] OF INT;
    END_VAR
    END_PROGRAM
    """
    res_arr = STParser().parse(src_arr, file_path="programs/u2.st")
    assert res_arr.success is False
    assert res_arr.diagnostics[0].code == "DF-SYN-004"


def test_invalid_expressions_and_unexpected_tokens() -> None:
    src_expr = """
    PROGRAM BadExpr
    VAR
        x : INT;
    END_VAR
    x := (1 + );
    END_PROGRAM
    """
    res_expr = STParser().parse(src_expr, file_path="programs/bad_expr.st")
    assert res_expr.success is False
    assert res_expr.diagnostics[0].line == 6
    assert res_expr.diagnostics[0].column is not None

    src_tok = """
    PROGRAM BadTok
    VAR
        x : INT;
    END_VAR
    x := 10 @ 2;
    END_PROGRAM
    """
    res_tok = STParser().parse(src_tok, file_path="programs/bad_tok.st")
    assert res_tok.success is False
    assert res_tok.diagnostics[0].line == 6
    assert res_tok.diagnostics[0].column is not None

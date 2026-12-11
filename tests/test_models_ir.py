"""Tests for DeltaForge IR, project config, and diagnostic models."""

import json

import pytest

from deltaforge.models.diagnostics import (
    Diagnostic,
    DiagnosticCategory,
    DiagnosticReport,
    Severity,
)
from deltaforge.models.ir import (
    BranchIR,
    CoilIR,
    CoilKind,
    ContactIR,
    ContactKind,
    CounterIR,
    DeviceIR,
    InstructionIR,
    NetworkIR,
    ProgramIR,
    ProjectIR,
    SourceLanguage,
    TimerIR,
    VariableIR,
)
from deltaforge.models.project import ProjectConfig


def test_project_ir_json_roundtrip() -> None:
    ir = ProjectIR(
        project_name="DemoLine",
        hardware_family="UNKNOWN",
        hardware_model="UNKNOWN",
        execution_order=["Main", "SafetyMon"],
        variables=[
            VariableIR(
                name="StartCmd",
                data_type="BOOL",
                initial_value=False,
                device=None,
                scope="GLOBAL",
                comment="Start pushbutton symbol",
            )
        ],
        devices=[DeviceIR(address="M0", symbol="AuxRun", data_type="BOOL")],
        programs=[
            ProgramIR(
                name="Main",
                source_language=SourceLanguage.LADDER_DSL,
                source_path="programs/main.ldsl",
                execution_order=0,
                compiled=True,
                networks=[
                    NetworkIR(
                        index=0,
                        label="StartStop",
                        elements=[
                            BranchIR(
                                paths=[
                                    [ContactIR(operand="StartCmd", kind=ContactKind.NO)],
                                    [ContactIR(operand="MotorRun", kind=ContactKind.NO)],
                                ]
                            ),
                            ContactIR(operand="StopNC", kind=ContactKind.NC),
                            CoilIR(operand="MotorRun", kind=CoilKind.SET),
                            TimerIR(device="T0", preset=50, timer_type="TON"),
                            CounterIR(device="C0", preset=10, counter_type="CTU"),
                        ],
                        instructions=[
                            InstructionIR(mnemonic="LD", operands=["StartCmd"], line=3)
                        ],
                    )
                ],
            )
        ],
    )

    serialized = ir.to_json()
    parsed = json.loads(serialized)
    assert parsed["schema_version"] == "1.0"
    assert parsed["execution_order"] == ["Main", "SafetyMon"]

    restored = ProjectIR.from_json(serialized)
    assert restored == ir


def test_project_config_requires_non_empty_name() -> None:
    with pytest.raises(ValueError):
        ProjectConfig.from_dict({"name": "   "})


def test_diagnostic_report_separates_structure_and_hardware() -> None:
    report = DiagnosticReport(
        project_name="PlantA",
        hardware_family="UNKNOWN",
        hardware_model="UNKNOWN",
        diagnostics=[
            Diagnostic(
                code="DF-HW-001",
                message="Unknown hardware",
                severity=Severity.WARNING,
                category=DiagnosticCategory.HARDWARE,
            ),
            Diagnostic(
                code="DF-SAFE-001",
                message="Review required",
                severity=Severity.INFO,
                category=DiagnosticCategory.SAFETY,
            ),
        ],
        structure_valid=True,
        syntax_checked=False,
        hardware_verified=False,
    )
    assert report.is_valid is True
    assert report.error_count == 0
    assert report.warning_count == 1
    assert report.info_count == 1
    as_dict = report.to_dict()
    assert as_dict["syntax_checked"] is False
    assert as_dict["hardware_verified"] is False
    assert as_dict["engineering_review_required"] is True

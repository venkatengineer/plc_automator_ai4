"""Tests for evidence-based Delta PLC hardware compatibility validation (Milestone 5)."""

import json
from pathlib import Path

from deltaforge.cli.main import EXIT_OK, EXIT_VALIDATION_ERROR, main
from deltaforge.hardware.base import VerificationStatus
from deltaforge.hardware.profiles import get_default_registry
from deltaforge.hardware.validator import HardwareCompatibilityValidator
from deltaforge.models.diagnostics import DiagnosticCategory, Severity
from deltaforge.models.ir import CounterIR, TimerIR
from deltaforge.models.project import ProgramFormat
from deltaforge.project.manager import ProjectManager
from deltaforge.validation.engine import ValidationEngine


def test_cpu_profiles_provenance_and_partial_verification() -> None:
    registry = get_default_registry()

    dvp14 = registry.get_profile("DVP", "DVP14SS2")
    assert dvp14.profile_verified is True
    assert dvp14.verification_status == VerificationStatus.VERIFIED
    assert dvp14.get_device_class("D").range_max == 4999
    assert len(dvp14.provenance) >= 1
    assert "DVP-ES2/EX2/SS2" in dvp14.provenance[0].source_title

    dvp16 = registry.get_profile("DVP", "DVP16ES2")
    assert dvp16.profile_verified is True
    assert dvp16.get_device_class("D").range_max == 9999

    as332 = registry.get_profile("AS", "AS332T-A")
    assert as332.profile_verified is True
    assert as332.get_device_class("D").range_max == 29999
    assert as332.get_device_class("SM").range_max == 2047

    ah530 = registry.get_profile("AH", "AHCPU530-EN")
    assert ah530.profile_verified is False
    assert ah530.verification_status == VerificationStatus.PARTIALLY_VERIFIED
    assert len(ah530.provenance) == 1
    for dc in ah530.device_classes:
        assert dc.range_min is None and dc.range_max is None

    unlisted = registry.get_profile("DVP", "DVP12SE-CUSTOM")
    assert unlisted.profile_verified is False
    assert unlisted.verification_status == VerificationStatus.UNVERIFIED


def test_addressing_conventions_ranges_and_readonly_checks() -> None:
    registry = get_default_registry()
    validator = HardwareCompatibilityValidator()

    dvp14 = registry.get_profile("DVP", "DVP14SS2")
    dvp16 = registry.get_profile("DVP", "DVP16ES2")
    as332 = registry.get_profile("AS", "AS332T-A")

    # Octal X/Y on DVP14SS2: X7 valid, X8 invalid, X0.0 invalid
    assert validator.validate_device_address("X7", dvp14, bit_access=True) == []
    diags_x8 = validator.validate_device_address("X8", dvp14, bit_access=True)
    assert any(d.code == "DF-HW-102" and d.evidence for d in diags_x8)
    diags_xdot = validator.validate_device_address("X0.0", dvp14, bit_access=True)
    assert any(d.code == "DF-HW-102" for d in diags_xdot)

    # Model-specific D register boundary: D5000 invalid on DVP14SS2, valid on DVP16ES2
    diags_d5000 = validator.validate_device_address("D5000", dvp14)
    assert any(d.code == "DF-HW-101" for d in diags_d5000)
    assert validator.validate_device_address("D5000", dvp16) == []

    # Read-only input X0 and special relay M1000 cannot be written
    assert any(
        d.code == "DF-HW-104"
        for d in validator.validate_device_address("X0", dvp14, write_access=True, bit_access=True)
    )
    assert any(
        d.code == "DF-HW-105"
        for d in validator.validate_device_address("M1000", dvp14, write_access=True, bit_access=True)
    )

    # AS332T-A Module.Bit X0.0..X63.15
    assert validator.validate_device_address("X63.15", as332, bit_access=True) == []
    assert any(
        d.code == "DF-HW-103"
        for d in validator.validate_device_address("X0.16", as332, bit_access=True)
    )
    assert any(
        d.code == "DF-HW-103"
        for d in validator.validate_device_address("X0", as332, bit_access=True)
    )


def test_instruction_operands_firmware_and_timers_counters() -> None:
    registry = get_default_registry()
    validator = HardwareCompatibilityValidator()
    dvp14 = registry.get_profile("DVP", "DVP14SS2")

    # Valid MOV K10 D0
    assert validator.validate_instruction("MOV", ["K10", "D0"], dvp14) == []

    # Invalid destination constant MOV D0 K10
    diags_const_dst = validator.validate_instruction("MOV", ["D0", "K10"], dvp14)
    assert any(d.code == "DF-HW-204" for d in diags_const_dst)

    # Invalid operand count MOV D0
    assert any(
        d.code == "DF-HW-203"
        for d in validator.validate_instruction("MOV", ["D0"], dvp14)
    )

    # Unlisted instruction is marked unverified warning, not unsupported error
    diags_unlisted = validator.validate_instruction("PID", ["D0", "D1"], dvp14)
    assert diags_unlisted[0].code == "DF-HW-202"
    assert diags_unlisted[0].severity == Severity.WARNING

    # Firmware-specific rule: DCMPT requires >= 2.8 on DVP14SS2
    assert any(
        d.code == "DF-HW-206"
        for d in validator.validate_instruction(
            "DCMPT", ["D0", "D10", "K4", "D20"], dvp14, firmware=""
        )
    )
    assert any(
        d.code == "DF-HW-205"
        for d in validator.validate_instruction(
            "DCMPT", ["D0", "D10", "K4", "D20"], dvp14, firmware="2.6"
        )
    )
    assert (
        validator.validate_instruction(
            "DCMPT", ["D0", "D10", "K4", "D20"], dvp14, firmware="2.8"
        )
        == []
    )

    # Timer & Counter specs
    assert validator.validate_timer(TimerIR(device="T255", preset="K100", timer_type="TON"), dvp14) == []
    assert any(
        d.code == "DF-HW-101"
        for d in validator.validate_timer(TimerIR(device="T256", preset="K100", timer_type="TON"), dvp14)
    )
    assert any(
        d.code == "DF-HW-301"
        for d in validator.validate_timer(TimerIR(device="T0", preset="K40000", timer_type="TON"), dvp14)
    )
    assert any(
        d.code == "DF-HW-303"
        for d in validator.validate_counter(
            CounterIR(device="C0", preset="K10", counter_type="CTU", reset_operand="M0"),
            dvp14,
        )
    )


def test_validation_engine_mixed_st_and_ladder_with_verified_and_partial_cpus(
    tmp_path: Path, capsys
) -> None:
    manager = ProjectManager()
    validator = ValidationEngine(manager=manager)
    proj = tmp_path / "VerifiedDVP"

    manager.init_project(
        proj, name="VerifiedDVP", family="DVP", model="DVP14SS2", firmware="2.8"
    )
    manager.add_program(proj, "Conveyor", ProgramFormat.LADDER_DSL)

    (proj / "variables" / "symbols.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "variables": [
                    {"name": "StartIn", "data_type": "BOOL", "device": "X0"},
                    {"name": "MotorOut", "data_type": "BOOL", "device": "Y0"},
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (proj / "programs" / "conveyor.ldsl").write_text(
        """PROGRAM Conveyor
NETWORK 0 "Valid DVP14SS2 Rung"
  NO X0
  TON T0 PRESET K50
  INSTR MOV K10 D0
  OUT Y0
END_PROGRAM
""",
        encoding="utf-8",
    )

    report = validator.validate_project(proj)
    assert report.is_valid is True
    assert report.syntax_checked is True
    assert report.hardware_verified is True
    assert report.instruction_compatibility_verified is True
    assert report.hardware_verification_status == "verified"
    assert report.engineering_review_required is True

    # Switching to partially verified AHCPU530-EN prevents hardware_verified=True
    manager.update_hardware_target(proj, "AH", "AHCPU530-EN", "")
    partial_report = validator.validate_project(proj)
    assert partial_report.syntax_checked is True
    assert partial_report.hardware_verified is False
    assert partial_report.hardware_verification_status == "partially_verified"

    # Invalid DVP14SS2 address via CLI returns exit code 1 with provenance evidence
    manager.update_hardware_target(proj, "DVP", "DVP14SS2", "2.8")
    (proj / "programs" / "conveyor.ldsl").write_text(
        """PROGRAM Conveyor
NETWORK 0 "Invalid Octal Input"
  NO X8
  OUT Y0
END_PROGRAM
""",
        encoding="utf-8",
    )
    rc = main(["check", "--project", str(proj), "--json"])
    assert rc == EXIT_VALIDATION_ERROR
    out = json.loads(capsys.readouterr().out)
    assert out["syntax_checked"] is True
    assert out["hardware_verified"] is False
    hw_errs = [
        d for d in out["diagnostics"]
        if d["category"] == DiagnosticCategory.HARDWARE.value and d["severity"] == "error"
    ]
    assert len(hw_errs) >= 1
    assert hw_errs[0]["cpu_model"] == "DVP14SS2"
    assert hw_errs[0]["evidence"] is not None

"""Evidence-based device, instruction, timer, and counter compatibility validator."""

from __future__ import annotations

import re
from dataclasses import dataclass

from deltaforge.hardware.base import (
    AddressingFormat,
    DeviceClassSpec,
    HardwareProfile,
    InstructionSpec,
    OperandConstraint,
    VerificationStatus,
)
from deltaforge.models.diagnostics import Diagnostic, DiagnosticCategory, Severity
from deltaforge.models.ir import CounterIR, TimerIR


_DEVICE_ADDR_RE = re.compile(r"^([A-Za-z]+)(\d+)(?:\.(\d+))?$")
_K_CONST_RE = re.compile(r"^K(-?\d+)$", re.IGNORECASE)
_H_CONST_RE = re.compile(r"^H([0-9A-Fa-f]+)$", re.IGNORECASE)
_HEX16_CONST_RE = re.compile(r"^16#([0-9A-Fa-f]+)$", re.IGNORECASE)
_INT_CONST_RE = re.compile(r"^-?\d+$")


@dataclass(frozen=True, slots=True)
class ParsedConstant:
    prefix: str  # "K" | "H" | "16#" | "INT"
    value: int


def parse_constant(token: str) -> ParsedConstant | None:
    """Parse a Delta constant literal (K10, HFF, 16#FF, or bare integer)."""
    s = token.strip()
    if m := _K_CONST_RE.match(s):
        return ParsedConstant("K", int(m.group(1)))
    if m := _H_CONST_RE.match(s):
        return ParsedConstant("H", int(m.group(1), 16))
    if m := _HEX16_CONST_RE.match(s):
        return ParsedConstant("16#", int(m.group(1), 16))
    if _INT_CONST_RE.match(s):
        return ParsedConstant("INT", int(s))
    return None


def parse_device_address(address: str) -> tuple[str, str, str | None] | None:
    """Split a physical PLC device address into (PREFIX, index_str, bit_str)."""
    m = _DEVICE_ADDR_RE.match(address.strip())
    if not m:
        return None
    return m.group(1).upper(), m.group(2), m.group(3)


def _parse_version_tuple(version_str: str) -> tuple[int, ...] | None:
    parts = [p for p in re.split(r"[^\d]+", version_str.strip()) if p]
    if not parts:
        return None
    return tuple(int(p) for p in parts)


class HardwareCompatibilityValidator:
    """Validates PLC devices, instructions, timers, and counters against a HardwareProfile."""

    def validate_profile_status(
        self,
        profile: HardwareProfile,
        *,
        file_path: str = "hardware/target.json",
    ) -> list[Diagnostic]:
        """Emit diagnostics reflecting the verification status of the selected CPU profile."""
        if profile.is_unknown:
            return [
                Diagnostic(
                    code="DF-HW-001",
                    message=(
                        "PLC hardware target is UNKNOWN. Device address ranges and "
                        "instruction compatibility cannot be verified."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    cpu_model=profile.model,
                    hint="Select a specific Delta DVP, AS, or AH CPU model.",
                )
            ]

        if profile.is_generic_placeholder:
            return [
                Diagnostic(
                    code="DF-HW-002",
                    message=(
                        f"Hardware profile '{profile.model}' is a broad family placeholder "
                        "(unverified). Select an exact CPU model for hardware validation."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    cpu_model=profile.model,
                    hint="Select a verified CPU model such as DVP14SS2, DVP16ES2, or AS332T-A.",
                )
            ]

        if profile.verification_status == VerificationStatus.PARTIALLY_VERIFIED:
            cit = (
                "; ".join(p.format_citation() for p in profile.provenance)
                or None
            )
            return [
                Diagnostic(
                    code="DF-HW-005",
                    message=(
                        f"CPU model '{profile.model}' is only partially verified "
                        "(catalog specs only; device ranges and instruction tables are unverified)."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    cpu_model=profile.model,
                    evidence=cit,
                )
            ]

        if not profile.profile_verified:
            return [
                Diagnostic(
                    code="DF-HW-002",
                    message=(
                        f"CPU model '{profile.model}' has no verified hardware "
                        "specification in DeltaForge."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    cpu_model=profile.model,
                )
            ]

        return []

    def validate_device_address(
        self,
        address: str,
        profile: HardwareProfile,
        *,
        write_access: bool = False,
        bit_access: bool = False,
        file_path: str | None = None,
        line: int | None = None,
        column: int | None = None,
    ) -> list[Diagnostic]:
        """Validate a device address against the selected CPU's verified specifications."""
        parsed = parse_device_address(address)
        if parsed is None:
            return []

        prefix, num_str, bit_str = parsed
        if not profile.profile_verified or profile.is_unknown:
            return [
                Diagnostic(
                    code="DF-HW-004",
                    message=(
                        f"Device '{address}' cannot be verified against "
                        f"{profile.verification_status.value} target '{profile.model}'."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                )
            ]

        dc = profile.get_device_class(prefix)
        if dc is None:
            cit = "; ".join(p.format_citation() for p in profile.provenance) or None
            return [
                Diagnostic(
                    code="DF-HW-100",
                    message=(
                        f"Device class '{prefix}' in '{address}' is not defined in "
                        f"verified CPU profile '{profile.model}'."
                    ),
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                    evidence=cit,
                )
            ]

        if not dc.verified or dc.range_min is None or dc.range_max is None:
            return [
                Diagnostic(
                    code="DF-HW-004",
                    message=(
                        f"Device class '{prefix}' range is unverified for '{profile.model}'."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                )
            ]

        evidence = dc.provenance.format_citation() if dc.provenance else None
        diagnostics: list[Diagnostic] = []

        val, fmt_diags = self._parse_and_check_address_format(
            address,
            dc,
            num_str,
            bit_str,
            bit_access=bit_access,
            profile=profile,
            file_path=file_path,
            line=line,
            column=column,
            evidence=evidence,
        )
        diagnostics.extend(fmt_diags)
        if val is None:
            return diagnostics

        if val < dc.range_min or val > dc.range_max:
            lo_str = (
                f"{dc.prefix}{oct(dc.range_min)[2:]}"
                if dc.addressing_format == AddressingFormat.OCTAL
                else f"{dc.prefix}{dc.range_min}"
            )
            hi_str = (
                f"{dc.prefix}{oct(dc.range_max)[2:]}"
                if dc.addressing_format == AddressingFormat.OCTAL
                else f"{dc.prefix}{dc.range_max}"
            )
            diagnostics.append(
                Diagnostic(
                    code="DF-HW-101",
                    message=(
                        f"Device '{address}' is out of range for {profile.model} "
                        f"(valid {dc.addressing_format.value} range: {lo_str}..{hi_str})."
                    ),
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                    evidence=evidence,
                )
            )
            return diagnostics

        if write_access:
            if not dc.writable:
                diagnostics.append(
                    Diagnostic(
                        code="DF-HW-104",
                        message=(
                            f"Device '{address}' ({dc.name}) is read-only on "
                            f"{profile.model} and cannot be used as a write destination."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                )
            for rule in dc.read_only_ranges:
                if rule.range_min <= val <= rule.range_max and rule.access == "R":
                    rule_ev = (
                        rule.provenance.format_citation()
                        if rule.provenance
                        else evidence
                    )
                    diagnostics.append(
                        Diagnostic(
                            code="DF-HW-105",
                            message=(
                                f"Device '{address}' is read-only on {profile.model}: "
                                f"{rule.note}"
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.HARDWARE,
                            file=file_path,
                            line=line,
                            column=column,
                            cpu_model=profile.model,
                            evidence=rule_ev,
                        )
                    )

        return diagnostics

    def _parse_and_check_address_format(
        self,
        raw: str,
        dc: DeviceClassSpec,
        num_str: str,
        bit_str: str | None,
        *,
        bit_access: bool,
        profile: HardwareProfile,
        file_path: str | None,
        line: int | None,
        column: int | None,
        evidence: str | None,
    ) -> tuple[int | None, list[Diagnostic]]:
        diags: list[Diagnostic] = []
        fmt = dc.addressing_format

        if fmt == AddressingFormat.OCTAL:
            if bit_str is not None:
                diags.append(
                    Diagnostic(
                        code="DF-HW-102",
                        message=(
                            f"Invalid address '{raw}' for {profile.model}: octal "
                            f"device '{dc.prefix}' does not support '.bit' notation."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                )
                return None, diags
            if any(ch in ("8", "9") for ch in num_str):
                diags.append(
                    Diagnostic(
                        code="DF-HW-102",
                        message=(
                            f"Invalid octal address '{raw}' on {profile.model}: "
                            f"'{dc.prefix}' uses octal numbering (digits 0-7 only)."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                )
                return None, diags
            return int(num_str, 8), diags

        if fmt == AddressingFormat.DECIMAL:
            if bit_str is not None:
                diags.append(
                    Diagnostic(
                        code="DF-HW-102",
                        message=(
                            f"Invalid address '{raw}' on {profile.model}: decimal "
                            f"device '{dc.prefix}' does not support '.bit' notation."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                )
                return None, diags
            return int(num_str, 10), diags

        if fmt == AddressingFormat.MODULE_BIT:
            val = int(num_str, 10)
            if bit_str is None:
                if bit_access:
                    diags.append(
                        Diagnostic(
                            code="DF-HW-103",
                            message=(
                                f"Address '{raw}' on {profile.model} omits '.bit' "
                                f"(bit contacts/coils use {dc.prefix}0.0..{dc.prefix}{dc.range_max}.{dc.bit_max}; "
                                f"'{raw}' alone denotes a 16-bit word)."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.HARDWARE,
                            file=file_path,
                            line=line,
                            column=column,
                            cpu_model=profile.model,
                            evidence=evidence,
                            hint=f"Use e.g. '{dc.prefix}{val}.0' for a bit contact/coil.",
                        )
                    )
                    return None, diags
                return val, diags

            bit_val = int(bit_str, 10)
            bmin = dc.bit_min if dc.bit_min is not None else 0
            bmax = dc.bit_max if dc.bit_max is not None else 15
            if bit_val < bmin or bit_val > bmax:
                diags.append(
                    Diagnostic(
                        code="DF-HW-103",
                        message=(
                            f"Bit index '.{bit_val}' in '{raw}' is out of range for "
                            f"{profile.model} (valid bit range: .{bmin}..{bmax})."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                )
                return None, diags
            return val, diags

        if fmt == AddressingFormat.WORD_OR_BIT:
            val = int(num_str, 10)
            if bit_str is not None:
                bit_val = int(bit_str, 10)
                bmin = dc.bit_min if dc.bit_min is not None else 0
                bmax = dc.bit_max if dc.bit_max is not None else 15
                if bit_val < bmin or bit_val > bmax:
                    diags.append(
                        Diagnostic(
                            code="DF-HW-103",
                            message=(
                                f"Bit index '.{bit_val}' in '{raw}' is out of range for "
                                f"{profile.model} (valid bit range: .{bmin}..{bmax})."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.HARDWARE,
                            file=file_path,
                            line=line,
                            column=column,
                            cpu_model=profile.model,
                            evidence=evidence,
                        )
                    )
                    return None, diags
            return val, diags

        return int(num_str, 10), diags

    def validate_instruction(
        self,
        mnemonic: str,
        operands: list[str],
        profile: HardwareProfile,
        *,
        firmware: str = "",
        file_path: str | None = None,
        line: int | None = None,
        column: int | None = None,
    ) -> list[Diagnostic]:
        """Validate an instruction mnemonic, operand count/types, and firmware limits."""
        if not profile.profile_verified or profile.is_unknown:
            return [
                Diagnostic(
                    code="DF-HW-201",
                    message=(
                        f"Instruction '{mnemonic}' cannot be verified against "
                        f"{profile.verification_status.value} target '{profile.model}'."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                )
            ]

        spec = profile.get_instruction(mnemonic)
        if spec is None or not spec.verified:
            # Never treat missing information as proof that an instruction is unsupported
            return [
                Diagnostic(
                    code="DF-HW-202",
                    message=(
                        f"Instruction '{mnemonic}' is not in DeltaForge's verified "
                        f"instruction table for '{profile.model}' (verification status: unverified)."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                    hint="Verify availability and operand rules in the official Delta programming manual.",
                )
            ]

        evidence = spec.provenance.format_citation() if spec.provenance else None
        diagnostics: list[Diagnostic] = []

        # Firmware applicability check
        if spec.min_firmware:
            req_fw = _parse_version_tuple(spec.min_firmware)
            if not firmware.strip():
                diagnostics.append(
                    Diagnostic(
                        code="DF-HW-206",
                        message=(
                            f"Instruction '{spec.mnemonic}' on {profile.model} requires "
                            f"firmware >= {spec.min_firmware}, but project firmware is unspecified."
                        ),
                        severity=Severity.WARNING,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                )
            else:
                cur_fw = _parse_version_tuple(firmware)
                if cur_fw is not None and req_fw is not None and cur_fw < req_fw:
                    diagnostics.append(
                        Diagnostic(
                            code="DF-HW-205",
                            message=(
                                f"Instruction '{spec.mnemonic}' requires firmware >= "
                                f"{spec.min_firmware} on {profile.model} (configured: {firmware})."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.HARDWARE,
                            file=file_path,
                            line=line,
                            column=column,
                            cpu_model=profile.model,
                            evidence=evidence,
                        )
                    )

        # Operand count check
        if len(operands) < spec.min_operands or (
            spec.max_operands is not None and len(operands) > spec.max_operands
        ):
            expected = (
                f"{spec.min_operands}"
                if spec.max_operands == spec.min_operands
                else f"{spec.min_operands}..{spec.max_operands}"
            )
            diagnostics.append(
                Diagnostic(
                    code="DF-HW-203",
                    message=(
                        f"Instruction '{spec.mnemonic}' on {profile.model} expects "
                        f"{expected} operand(s), got {len(operands)}."
                    ),
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                    evidence=evidence,
                )
            )
            return diagnostics

        # Per-operand constraints
        for op_str, constraint in zip(operands, spec.operand_constraints):
            diagnostics.extend(
                self._validate_operand(
                    spec,
                    op_str,
                    constraint,
                    profile,
                    file_path=file_path,
                    line=line,
                    column=column,
                    evidence=evidence,
                )
            )

        return diagnostics

    def _validate_operand(
        self,
        spec: InstructionSpec,
        op_str: str,
        constraint: OperandConstraint,
        profile: HardwareProfile,
        *,
        file_path: str | None,
        line: int | None,
        column: int | None,
        evidence: str | None,
    ) -> list[Diagnostic]:
        const = parse_constant(op_str)
        if const is not None:
            if not constraint.allow_constants or constraint.writable_required:
                return [
                    Diagnostic(
                        code="DF-HW-204",
                        message=(
                            f"Operand {constraint.role} ('{op_str}') of '{spec.mnemonic}' "
                            f"on {profile.model} cannot be a constant."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                ]
            if (
                const.prefix != "INT"
                and constraint.constant_prefixes
                and const.prefix.upper() not in constraint.constant_prefixes
            ):
                return [
                    Diagnostic(
                        code="DF-HW-204",
                        message=(
                            f"Constant '{op_str}' uses prefix '{const.prefix}' which is "
                            f"not listed for {spec.mnemonic} {constraint.role} on {profile.model} "
                            f"(allowed: {', '.join(constraint.constant_prefixes)})."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                ]
            if (
                constraint.constant_min is not None
                and const.value < constraint.constant_min
            ) or (
                constraint.constant_max is not None
                and const.value > constraint.constant_max
            ):
                return [
                    Diagnostic(
                        code="DF-HW-204",
                        message=(
                            f"Constant '{op_str}' for {spec.mnemonic} {constraint.role} "
                            f"is out of range ({constraint.constant_min}..{constraint.constant_max})."
                        ),
                        severity=Severity.ERROR,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        column=column,
                        cpu_model=profile.model,
                        evidence=evidence,
                    )
                ]
            return []

        parsed = parse_device_address(op_str)
        if parsed is None:
            # Symbolic variable name (not yet bound to physical address) -> unverified warning
            return [
                Diagnostic(
                    code="DF-HW-207",
                    message=(
                        f"Symbolic operand '{op_str}' on '{spec.mnemonic}' has no verified "
                        f"physical device binding for {profile.model}."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                )
            ]

        prefix = parsed[0]
        if constraint.allowed_prefixes and prefix not in constraint.allowed_prefixes:
            return [
                Diagnostic(
                    code="DF-HW-204",
                    message=(
                        f"Operand {constraint.role} ('{op_str}') of '{spec.mnemonic}' on "
                        f"{profile.model} uses disallowed device class '{prefix}' "
                        f"(allowed: {', '.join(constraint.allowed_prefixes)})."
                    ),
                    severity=Severity.ERROR,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    column=column,
                    cpu_model=profile.model,
                    evidence=evidence,
                )
            ]

        return self.validate_device_address(
            op_str,
            profile,
            write_access=constraint.writable_required,
            bit_access=False,
            file_path=file_path,
            line=line,
            column=column,
        )

    def validate_timer(
        self,
        timer: TimerIR,
        profile: HardwareProfile,
        *,
        file_path: str | None = None,
        line: int | None = None,
    ) -> list[Diagnostic]:
        """Validate a Ladder TimerIR against documented TimerSpecs."""
        if not profile.profile_verified or profile.is_unknown:
            return [
                Diagnostic(
                    code="DF-HW-004",
                    message=(
                        f"Timer '{timer.timer_type} {timer.device}' cannot be verified "
                        f"against {profile.verification_status.value} target '{profile.model}'."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    cpu_model=profile.model,
                )
            ]

        diags: list[Diagnostic] = []
        diags.extend(
            self.validate_device_address(
                timer.device,
                profile,
                write_access=True,
                bit_access=False,
                file_path=file_path,
                line=line,
            )
        )

        # Check documented timer instruction & preset constraints
        spec = profile.timer_specs[0] if profile.timer_specs else None
        if timer.timer_type.upper() == "TOF":
            diags.append(
                Diagnostic(
                    code="DF-HW-302",
                    message=(
                        f"Generic Ladder DSL timer 'TOF' on {profile.model} is unverified; "
                        f"documented native timer instruction is "
                        f"{', '.join(t.instruction for t in profile.timer_specs) or 'unspecified'}."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    cpu_model=profile.model,
                    evidence=spec.provenance.format_citation() if spec and spec.provenance else None,
                )
            )

        if spec is not None:
            ev = spec.provenance.format_citation() if spec.provenance else None
            preset_str = str(timer.preset)
            const = parse_constant(preset_str)
            if const is not None:
                if (
                    spec.preset_min is not None and const.value < spec.preset_min
                ) or (
                    spec.preset_max is not None and const.value > spec.preset_max
                ):
                    diags.append(
                        Diagnostic(
                            code="DF-HW-301",
                            message=(
                                f"Timer '{timer.device}' preset '{timer.preset}' is out of "
                                f"documented range ({spec.preset_min}..{spec.preset_max}) on {profile.model}."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.HARDWARE,
                            file=file_path,
                            line=line,
                            cpu_model=profile.model,
                            evidence=ev,
                        )
                    )
            else:
                parsed = parse_device_address(preset_str)
                if parsed is not None:
                    if (
                        spec.allowed_preset_prefixes
                        and parsed[0] not in spec.allowed_preset_prefixes
                    ):
                        diags.append(
                            Diagnostic(
                                code="DF-HW-301",
                                message=(
                                    f"Timer '{timer.device}' preset register '{preset_str}' is "
                                    f"not in documented preset classes "
                                    f"({', '.join(spec.allowed_preset_prefixes)}) on {profile.model}."
                                ),
                                severity=Severity.ERROR,
                                category=DiagnosticCategory.HARDWARE,
                                file=file_path,
                                line=line,
                                cpu_model=profile.model,
                                evidence=ev,
                            )
                        )
                    else:
                        diags.extend(
                            self.validate_device_address(
                                preset_str,
                                profile,
                                file_path=file_path,
                                line=line,
                            )
                        )
        return diags

    def validate_counter(
        self,
        counter: CounterIR,
        profile: HardwareProfile,
        *,
        file_path: str | None = None,
        line: int | None = None,
    ) -> list[Diagnostic]:
        """Validate a Ladder CounterIR against documented CounterSpecs."""
        if not profile.profile_verified or profile.is_unknown:
            return [
                Diagnostic(
                    code="DF-HW-004",
                    message=(
                        f"Counter '{counter.counter_type} {counter.device}' cannot be "
                        f"verified against {profile.verification_status.value} target '{profile.model}'."
                    ),
                    severity=Severity.WARNING,
                    category=DiagnosticCategory.HARDWARE,
                    file=file_path,
                    line=line,
                    cpu_model=profile.model,
                )
            ]

        diags: list[Diagnostic] = []
        diags.extend(
            self.validate_device_address(
                counter.device,
                profile,
                write_access=True,
                bit_access=False,
                file_path=file_path,
                line=line,
            )
        )

        # Match CounterSpec by device prefix (C vs HC) if available
        parsed_dev = parse_device_address(counter.device)
        dev_prefix = parsed_dev[0] if parsed_dev else "C"
        dev_num = int(parsed_dev[1], 10) if parsed_dev else None
        spec = None
        for cs in profile.counter_specs:
            if cs.device_prefix.upper() == dev_prefix:
                if (
                    dev_num is not None
                    and cs.range_min is not None
                    and cs.range_max is not None
                    and cs.range_min <= dev_num <= cs.range_max
                ):
                    spec = cs
                    break
                if spec is None:
                    spec = cs

        if spec is not None:
            ev = spec.provenance.format_citation() if spec.provenance else None
            if counter.reset_operand and not spec.supports_inline_reset:
                diags.append(
                    Diagnostic(
                        code="DF-HW-303",
                        message=(
                            f"Counter '{counter.device}' specifies inline RESET_ON "
                            f"'{counter.reset_operand}', whereas {profile.model} {spec.instruction} "
                            f"uses a separate {spec.reset_instruction or 'RST'} instruction."
                        ),
                        severity=Severity.WARNING,
                        category=DiagnosticCategory.HARDWARE,
                        file=file_path,
                        line=line,
                        cpu_model=profile.model,
                        evidence=ev,
                    )
                )

            preset_str = str(counter.preset)
            const = parse_constant(preset_str)
            if const is not None:
                if (
                    spec.preset_min is not None and const.value < spec.preset_min
                ) or (
                    spec.preset_max is not None and const.value > spec.preset_max
                ):
                    diags.append(
                        Diagnostic(
                            code="DF-HW-301",
                            message=(
                                f"Counter '{counter.device}' preset '{counter.preset}' is "
                                f"out of documented range ({spec.preset_min}..{spec.preset_max}) "
                                f"on {profile.model}."
                            ),
                            severity=Severity.ERROR,
                            category=DiagnosticCategory.HARDWARE,
                            file=file_path,
                            line=line,
                            cpu_model=profile.model,
                            evidence=ev,
                        )
                    )
            else:
                parsed_p = parse_device_address(preset_str)
                if parsed_p is not None and spec.allowed_preset_prefixes:
                    if parsed_p[0] not in spec.allowed_preset_prefixes:
                        diags.append(
                            Diagnostic(
                                code="DF-HW-301",
                                message=(
                                    f"Counter '{counter.device}' preset register '{preset_str}' "
                                    f"is not in documented preset classes "
                                    f"({', '.join(spec.allowed_preset_prefixes)}) on {profile.model}."
                                ),
                                severity=Severity.ERROR,
                                category=DiagnosticCategory.HARDWARE,
                                file=file_path,
                                line=line,
                                cpu_model=profile.model,
                                evidence=ev,
                            )
                        )
                    else:
                        diags.extend(
                            self.validate_device_address(
                                preset_str,
                                profile,
                                file_path=file_path,
                                line=line,
                            )
                        )
        return diags

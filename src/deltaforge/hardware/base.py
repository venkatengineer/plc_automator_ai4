"""Base models and provenance schema for Delta Electronics PLC hardware profiles."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class HardwareFamily(str, Enum):
    """Supported Delta PLC architecture families plus explicit UNKNOWN."""

    UNKNOWN = "UNKNOWN"
    DVP = "DVP"
    AS = "AS"
    AH = "AH"


class VerificationStatus(str, Enum):
    """Evidence-based verification status for hardware specifications."""

    VERIFIED = "verified"
    PARTIALLY_VERIFIED = "partially_verified"
    UNVERIFIED = "unverified"
    UNSUPPORTED = "unsupported"
    UNKNOWN = "unknown"


class AddressingFormat(str, Enum):
    """Numbering and structural addressing convention for a device class."""

    UNSPECIFIED = "unspecified"
    DECIMAL = "decimal"
    OCTAL = "octal"
    MODULE_BIT = "module_bit"
    WORD_OR_BIT = "word_or_bit"


@dataclass(frozen=True, slots=True)
class ProvenanceRecord:
    """Official documentation citation supporting a hardware specification."""

    source_title: str
    source_ref: str
    revision: str
    section: str
    applicable_models: tuple[str, ...]
    status: VerificationStatus = VerificationStatus.VERIFIED

    def format_citation(self) -> str:
        return f"{self.source_title} ({self.revision}), {self.section}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_title": self.source_title,
            "source_ref": self.source_ref,
            "revision": self.revision,
            "section": self.section,
            "applicable_models": list(self.applicable_models),
            "status": self.status.value,
        }


@dataclass(frozen=True, slots=True)
class SpecialDeviceRule:
    """Documented access or usage restriction on a sub-range of a device class."""

    prefix: str
    range_min: int
    range_max: int
    access: str  # "R" | "R/W" | "reserved"
    note: str
    provenance: ProvenanceRecord | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "prefix": self.prefix,
            "range_min": self.range_min,
            "range_max": self.range_max,
            "access": self.access,
            "note": self.note,
            "provenance": self.provenance.to_dict() if self.provenance else None,
        }


@dataclass(frozen=True, slots=True)
class DeviceClassSpec:
    """Metadata for a PLC device class (e.g. X, Y, M, D, T, C).

    Unverified ranges leave range_min and range_max as None so DeltaForge
    never invents unverified hardware limits.
    """

    prefix: str
    name: str
    description: str
    numbering_base: str = "unspecified"
    range_min: int | None = None
    range_max: int | None = None
    verified: bool = False
    notes: str = ""
    addressing_format: AddressingFormat = AddressingFormat.UNSPECIFIED
    bit_min: int | None = None
    bit_max: int | None = None
    writable: bool = True
    read_only_ranges: tuple[SpecialDeviceRule, ...] = ()
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    provenance: ProvenanceRecord | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "prefix": self.prefix,
            "name": self.name,
            "description": self.description,
            "numbering_base": self.numbering_base,
            "addressing_format": self.addressing_format.value,
            "range_min": self.range_min,
            "range_max": self.range_max,
            "bit_min": self.bit_min,
            "bit_max": self.bit_max,
            "writable": self.writable,
            "verified": self.verified,
            "verification_status": self.verification_status.value,
            "notes": self.notes,
            "read_only_ranges": [r.to_dict() for r in self.read_only_ranges],
            "provenance": self.provenance.to_dict() if self.provenance else None,
        }


@dataclass(frozen=True, slots=True)
class OperandConstraint:
    """Documented operand constraint for a PLC instruction parameter."""

    role: str
    allowed_prefixes: tuple[str, ...]
    allow_constants: bool = False
    constant_prefixes: tuple[str, ...] = ()
    constant_min: int | None = None
    constant_max: int | None = None
    writable_required: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "allowed_prefixes": list(self.allowed_prefixes),
            "allow_constants": self.allow_constants,
            "constant_prefixes": list(self.constant_prefixes),
            "constant_min": self.constant_min,
            "constant_max": self.constant_max,
            "writable_required": self.writable_required,
        }


@dataclass(frozen=True, slots=True)
class InstructionSpec:
    """Metadata and operand constraints for a documented PLC instruction."""

    mnemonic: str
    description: str
    verified: bool = False
    min_operands: int = 0
    max_operands: int | None = None
    operand_constraints: tuple[OperandConstraint, ...] = ()
    applicable_models: tuple[str, ...] = ()
    min_firmware: str | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    provenance: ProvenanceRecord | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "mnemonic": self.mnemonic,
            "description": self.description,
            "verified": self.verified,
            "verification_status": self.verification_status.value,
            "min_operands": self.min_operands,
            "max_operands": self.max_operands,
            "operand_constraints": [c.to_dict() for c in self.operand_constraints],
            "applicable_models": list(self.applicable_models),
            "min_firmware": self.min_firmware,
            "provenance": self.provenance.to_dict() if self.provenance else None,
        }


@dataclass(frozen=True, slots=True)
class TimerSpec:
    """Documented timer specification for a Delta PLC CPU model."""

    instruction: str
    device_prefix: str
    range_min: int | None
    range_max: int | None
    preset_min: int | None
    preset_max: int | None
    allowed_preset_prefixes: tuple[str, ...] = ()
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    provenance: ProvenanceRecord | None = None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "instruction": self.instruction,
            "device_prefix": self.device_prefix,
            "range_min": self.range_min,
            "range_max": self.range_max,
            "preset_min": self.preset_min,
            "preset_max": self.preset_max,
            "allowed_preset_prefixes": list(self.allowed_preset_prefixes),
            "verification_status": self.verification_status.value,
            "notes": self.notes,
            "provenance": self.provenance.to_dict() if self.provenance else None,
        }


@dataclass(frozen=True, slots=True)
class CounterSpec:
    """Documented counter specification for a Delta PLC CPU model."""

    instruction: str
    device_prefix: str
    range_min: int | None
    range_max: int | None
    preset_min: int | None
    preset_max: int | None
    allowed_preset_prefixes: tuple[str, ...] = ()
    reset_instruction: str | None = None
    supports_inline_reset: bool = False
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    provenance: ProvenanceRecord | None = None
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "instruction": self.instruction,
            "device_prefix": self.device_prefix,
            "range_min": self.range_min,
            "range_max": self.range_max,
            "preset_min": self.preset_min,
            "preset_max": self.preset_max,
            "allowed_preset_prefixes": list(self.allowed_preset_prefixes),
            "reset_instruction": self.reset_instruction,
            "supports_inline_reset": self.supports_inline_reset,
            "verification_status": self.verification_status.value,
            "notes": self.notes,
            "provenance": self.provenance.to_dict() if self.provenance else None,
        }


@dataclass(frozen=True, slots=True)
class HardwareProfile:
    """Hardware compatibility specification for a Delta PLC family or CPU model."""

    family: HardwareFamily
    model: str
    manufacturer: str = "Delta Electronics"
    ispsoft_reference: str = "3.24"
    profile_verified: bool = False
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    is_generic_placeholder: bool = False
    description: str = ""
    firmware_notes: str = ""
    supported_firmware_examples: tuple[str, ...] = ()
    data_types: tuple[str, ...] = ()
    device_classes: tuple[DeviceClassSpec, ...] = ()
    supported_instructions: tuple[InstructionSpec, ...] = ()
    timer_specs: tuple[TimerSpec, ...] = ()
    counter_specs: tuple[CounterSpec, ...] = ()
    restrictions: tuple[str, ...] = ()
    provenance: tuple[ProvenanceRecord, ...] = ()

    @property
    def is_unknown(self) -> bool:
        return self.family == HardwareFamily.UNKNOWN or self.model.upper() == "UNKNOWN"

    def get_device_class(self, prefix: str) -> DeviceClassSpec | None:
        key = prefix.upper()
        for dc in self.device_classes:
            if dc.prefix.upper() == key:
                return dc
        return None

    def get_instruction(self, mnemonic: str) -> InstructionSpec | None:
        key = mnemonic.upper()
        for inst in self.supported_instructions:
            if inst.mnemonic.upper() == key:
                return inst
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "manufacturer": self.manufacturer,
            "ispsoft_reference": self.ispsoft_reference,
            "family": self.family.value,
            "model": self.model,
            "is_unknown": self.is_unknown,
            "is_generic_placeholder": self.is_generic_placeholder,
            "profile_verified": self.profile_verified,
            "verification_status": self.verification_status.value,
            "description": self.description,
            "firmware_notes": self.firmware_notes,
            "supported_firmware_examples": list(self.supported_firmware_examples),
            "data_types": list(self.data_types),
            "device_classes": [d.to_dict() for d in self.device_classes],
            "supported_instructions": [
                i.to_dict() for i in self.supported_instructions
            ],
            "timer_specs": [t.to_dict() for t in self.timer_specs],
            "counter_specs": [c.to_dict() for c in self.counter_specs],
            "restrictions": list(self.restrictions),
            "provenance": [p.to_dict() for p in self.provenance],
        }

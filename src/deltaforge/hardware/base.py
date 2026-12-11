"""Base models for Delta Electronics PLC hardware profiles."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class HardwareFamily(str, Enum):
    """Supported Delta PLC architecture families plus explicit UNKNOWN."""

    UNKNOWN = "UNKNOWN"
    DVP = "DVP"
    AS = "AS"
    AH = "AH"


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

    def to_dict(self) -> dict[str, Any]:
        return {
            "prefix": self.prefix,
            "name": self.name,
            "description": self.description,
            "numbering_base": self.numbering_base,
            "range_min": self.range_min,
            "range_max": self.range_max,
            "verified": self.verified,
            "notes": self.notes,
        }


@dataclass(frozen=True, slots=True)
class InstructionSpec:
    """Metadata for a PLC instruction supported by a hardware profile."""

    mnemonic: str
    description: str
    verified: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "mnemonic": self.mnemonic,
            "description": self.description,
            "verified": self.verified,
        }


@dataclass(frozen=True, slots=True)
class HardwareProfile:
    """Hardware compatibility specification for a Delta PLC family or model."""

    family: HardwareFamily
    model: str
    manufacturer: str = "Delta Electronics"
    ispsoft_reference: str = "3.24"
    profile_verified: bool = False
    description: str = ""
    data_types: tuple[str, ...] = ()
    device_classes: tuple[DeviceClassSpec, ...] = ()
    supported_instructions: tuple[InstructionSpec, ...] = ()
    restrictions: tuple[str, ...] = ()

    @property
    def is_unknown(self) -> bool:
        return self.family == HardwareFamily.UNKNOWN or self.model.upper() == "UNKNOWN"

    def to_dict(self) -> dict[str, Any]:
        return {
            "manufacturer": self.manufacturer,
            "ispsoft_reference": self.ispsoft_reference,
            "family": self.family.value,
            "model": self.model,
            "is_unknown": self.is_unknown,
            "profile_verified": self.profile_verified,
            "description": self.description,
            "data_types": list(self.data_types),
            "device_classes": [d.to_dict() for d in self.device_classes],
            "supported_instructions": [
                i.to_dict() for i in self.supported_instructions
            ],
            "restrictions": list(self.restrictions),
        }

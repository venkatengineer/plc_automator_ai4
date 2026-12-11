"""Delta PLC hardware compatibility layer."""

from deltaforge.hardware.base import (
    AddressingFormat,
    CounterSpec,
    DeviceClassSpec,
    HardwareFamily,
    HardwareProfile,
    InstructionSpec,
    OperandConstraint,
    ProvenanceRecord,
    SpecialDeviceRule,
    TimerSpec,
    VerificationStatus,
)
from deltaforge.hardware.profiles import (
    HardwareRegistry,
    get_default_registry,
)

__all__ = [
    "AddressingFormat",
    "CounterSpec",
    "DeviceClassSpec",
    "HardwareFamily",
    "HardwareProfile",
    "HardwareRegistry",
    "InstructionSpec",
    "OperandConstraint",
    "ProvenanceRecord",
    "SpecialDeviceRule",
    "TimerSpec",
    "VerificationStatus",
    "get_default_registry",
]

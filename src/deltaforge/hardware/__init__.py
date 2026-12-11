"""Delta PLC hardware compatibility layer."""

from deltaforge.hardware.base import (
    DeviceClassSpec,
    HardwareFamily,
    HardwareProfile,
    InstructionSpec,
)
from deltaforge.hardware.profiles import (
    HardwareRegistry,
    get_default_registry,
)

__all__ = [
    "DeviceClassSpec",
    "HardwareFamily",
    "HardwareProfile",
    "HardwareRegistry",
    "InstructionSpec",
    "get_default_registry",
]

"""Hardware profile registry for Delta Electronics PLC families.

Note: In Milestone 1, exact device ranges and instruction tables are NOT
hardcoded for unverified CPU models. The explicit UNKNOWN profile is used by
default, and DVP/AS/AH family profiles record structural placeholders with
profile_verified=False until verified against official Delta manuals and
ISPSoft 3.24 in Milestone 5.
"""

from __future__ import annotations

from deltaforge.hardware.base import (
    DeviceClassSpec,
    HardwareFamily,
    HardwareProfile,
)


UNKNOWN_PROFILE = HardwareProfile(
    family=HardwareFamily.UNKNOWN,
    model="UNKNOWN",
    profile_verified=False,
    description=(
        "Explicit UNKNOWN PLC target. Use this profile until the physical "
        "Delta PLC family and CPU model are confirmed."
    ),
    data_types=(),
    device_classes=(),
    supported_instructions=(),
    restrictions=(
        "Hardware device ranges are unknown and cannot be verified.",
        "Instruction availability cannot be verified against a target CPU.",
        "Do not assume DVP, AS, or AH addressing conventions.",
    ),
)

DVP_FAMILY_PROFILE = HardwareProfile(
    family=HardwareFamily.DVP,
    model="DVP-GENERIC-UNVERIFIED",
    profile_verified=False,
    description=(
        "Delta DVP family architecture placeholder. Device ranges and instruction "
        "sets vary significantly across DVP series (e.g., SS2, SA2, SX2, SE, SV2) "
        "and require a verified CPU model profile."
    ),
    data_types=("BOOL", "INT", "DINT", "WORD", "DWORD", "REAL"),
    device_classes=(
        DeviceClassSpec(
            prefix="X",
            name="External Input",
            description="Discrete input points (CPU-model dependent).",
            numbering_base="family-dependent (verify CPU manual)",
            verified=False,
            notes="Exact range depends on specific DVP CPU model and I/O modules.",
        ),
        DeviceClassSpec(
            prefix="Y",
            name="External Output",
            description="Discrete output points (CPU-model dependent).",
            numbering_base="family-dependent (verify CPU manual)",
            verified=False,
            notes="Exact range depends on specific DVP CPU model and I/O modules.",
        ),
        DeviceClassSpec(
            prefix="M",
            name="Auxiliary Relay",
            description="Internal bit relays (CPU-model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="D",
            name="Data Register",
            description="16-bit data registers (CPU-model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="T",
            name="Timer",
            description="Timer devices (CPU-model dependent time base and range).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="C",
            name="Counter",
            description="Counter devices (CPU-model dependent 16/32-bit ranges).",
            verified=False,
        ),
    ),
    supported_instructions=(),
    restrictions=(
        "Generic DVP profile is unverified; specify an exact verified CPU model before hardware validation.",
        "DVP-series models differ in octal vs decimal I/O numbering, ST support, and register capacities.",
    ),
)

AS_FAMILY_PROFILE = HardwareProfile(
    family=HardwareFamily.AS,
    model="AS-GENERIC-UNVERIFIED",
    profile_verified=False,
    description=(
        "Delta AS series family architecture placeholder (ISPSoft 3.24 target family). "
        "Exact capacities and instructions require a verified AS CPU model profile."
    ),
    data_types=("BOOL", "INT", "DINT", "UINT", "UDINT", "WORD", "DWORD", "REAL", "STRING"),
    device_classes=(
        DeviceClassSpec(
            prefix="X",
            name="External Input",
            description="Digital input points (CPU/module configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="Y",
            name="External Output",
            description="Digital output points (CPU/module configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="M",
            name="Auxiliary Relay",
            description="Internal auxiliary bit devices (model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="D",
            name="Data Register",
            description="Data register memory (model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="T",
            name="Timer",
            description="Timer devices (model dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="C",
            name="Counter",
            description="Counter devices (model dependent).",
            verified=False,
        ),
    ),
    supported_instructions=(),
    restrictions=(
        "Generic AS profile is unverified; exact AS200/AS300 capacities must be verified in Milestone 5.",
    ),
)

AH_FAMILY_PROFILE = HardwareProfile(
    family=HardwareFamily.AH,
    model="AH-GENERIC-UNVERIFIED",
    profile_verified=False,
    description=(
        "Delta AH series modular PLC family architecture placeholder. "
        "Exact module addressing and instructions require a verified AH CPU profile."
    ),
    data_types=("BOOL", "INT", "DINT", "UINT", "UDINT", "WORD", "DWORD", "REAL", "STRING"),
    device_classes=(
        DeviceClassSpec(
            prefix="X",
            name="External Input",
            description="Modular input addresses (rack/slot configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="Y",
            name="External Output",
            description="Modular output addresses (rack/slot configuration dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="M",
            name="Auxiliary Relay",
            description="Internal bit memory (CPU dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="D",
            name="Data Register",
            description="Data register memory (CPU dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="T",
            name="Timer",
            description="Timer devices (CPU dependent).",
            verified=False,
        ),
        DeviceClassSpec(
            prefix="C",
            name="Counter",
            description="Counter devices (CPU dependent).",
            verified=False,
        ),
    ),
    supported_instructions=(),
    restrictions=(
        "Generic AH profile is unverified; exact AH500 CPU capabilities must be verified in Milestone 5.",
    ),
)


class HardwareRegistry:
    """Registry of available Delta PLC hardware profiles."""

    def __init__(self) -> None:
        self._profiles: dict[HardwareFamily, HardwareProfile] = {
            HardwareFamily.UNKNOWN: UNKNOWN_PROFILE,
            HardwareFamily.DVP: DVP_FAMILY_PROFILE,
            HardwareFamily.AS: AS_FAMILY_PROFILE,
            HardwareFamily.AH: AH_FAMILY_PROFILE,
        }

    def list_profiles(self) -> list[HardwareProfile]:
        """Return all registered hardware profiles in canonical order."""
        order = (
            HardwareFamily.UNKNOWN,
            HardwareFamily.DVP,
            HardwareFamily.AS,
            HardwareFamily.AH,
        )
        return [self._profiles[fam] for fam in order]

    def get_profile(self, family: str | HardwareFamily) -> HardwareProfile:
        """Look up a hardware profile by family name, raising ValueError if unknown."""
        try:
            fam = (
                family
                if isinstance(family, HardwareFamily)
                else HardwareFamily(str(family).strip().upper())
            )
        except ValueError as exc:
            valid = ", ".join(f.value for f in HardwareFamily)
            raise ValueError(
                f"Unsupported hardware family {family!r}. Valid families: {valid}"
            ) from exc
        return self._profiles[fam]


_DEFAULT_REGISTRY = HardwareRegistry()


def get_default_registry() -> HardwareRegistry:
    """Return the shared default hardware profile registry."""
    return _DEFAULT_REGISTRY

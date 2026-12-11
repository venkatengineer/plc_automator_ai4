"""Tests for Delta PLC hardware compatibility registry."""

import pytest

from deltaforge.hardware.base import HardwareFamily
from deltaforge.hardware.profiles import get_default_registry


def test_registry_lists_all_required_families() -> None:
    registry = get_default_registry()
    families = [p.family for p in registry.list_profiles()]
    assert families == [
        HardwareFamily.UNKNOWN,
        HardwareFamily.DVP,
        HardwareFamily.AS,
        HardwareFamily.AH,
    ]


def test_unknown_profile_is_explicit_and_has_no_fabricated_ranges() -> None:
    registry = get_default_registry()
    unknown = registry.get_profile("UNKNOWN")
    assert unknown.is_unknown is True
    assert unknown.profile_verified is False
    assert unknown.device_classes == ()
    assert unknown.supported_instructions == ()


def test_family_profiles_do_not_invent_device_ranges() -> None:
    registry = get_default_registry()
    for fam in ("DVP", "AS", "AH"):
        profile = registry.get_profile(fam)
        assert profile.is_unknown is False
        assert profile.profile_verified is False
        for dc in profile.device_classes:
            assert dc.verified is False
            assert dc.range_min is None
            assert dc.range_max is None


def test_unsupported_family_raises_value_error() -> None:
    registry = get_default_registry()
    with pytest.raises(ValueError):
        registry.get_profile("NON_EXISTENT_PLC")

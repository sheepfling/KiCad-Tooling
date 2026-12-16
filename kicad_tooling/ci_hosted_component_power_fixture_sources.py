"""Source paths and digests for synthetic component power-pin fixtures."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def component_power_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return source-bound inputs for the same-voltage IC supply rule."""
    root = fixture_root / "same-voltage-power-input-split"
    return {
        "same-voltage-power-input-split-fault": root / "fault.kicad_sch",
        "same-voltage-power-input-common-control": root / "control.kicad_sch",
    }


def repeated_supply_pin_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the repeated-function supply-pin fault and common-net control."""
    root = fixture_root / "component-repeated-supply-pin-native"
    return {
        "repeated-supply-pin-split-fault": root / "fault.kicad_sch",
        "repeated-supply-pin-common-control": root / "control.kicad_sch",
    }


COMPONENT_POWER_FIXTURE_SOURCE_HASHES = MappingProxyType(
    {
        "same-voltage-power-input-split-fault": (
            "a83fb517ec8c31cd3c90ca31e1ecf117cf7397e273b659e6a928a32e44b21ce3"
        ),
        "same-voltage-power-input-common-control": (
            "3b9f69a92e9e46a574c3b4a54ec801995bd82867e24e706400021944deae69a3"
        ),
    }
)

REPEATED_SUPPLY_PIN_SOURCE_HASHES = MappingProxyType(
    {
        "repeated-supply-pin-split-fault": (
            "f31eebb32f1b03f215141cabaeeb736c05a3c7403efe85acc9ae2aa3d66046c7"
        ),
        "repeated-supply-pin-common-control": (
            "8591bb3d83a0bd263ca0ee5c281149af2acf8fde2d3a907eb31ddf29250bbf12"
        ),
    }
)

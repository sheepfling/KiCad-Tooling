"""Synthetic native sources for generic connector power-input all-open review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the generic-power-input fault and common-net control."""
    directory = fixture_root / "connector-generic-power-input-all-open-native"
    return {
        "generic-power-input-all-open-fault": directory / "fault.kicad_sch",
        "generic-power-input-all-open-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-input-all-open-fault": (
            "1e113612679f03773217d2156a2a6788742767f1fa493f6f73c9ae9cdb385d98"
        ),
        "generic-power-input-all-open-control": (
            "304c4ca02a857de475e5ac79d7264b4291558a98b737eca8d372b867d109067d"
        ),
    }
)

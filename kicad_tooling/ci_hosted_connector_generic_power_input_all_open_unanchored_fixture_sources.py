"""Synthetic native sources for unanchored generic connector power-input review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the unanchored fault and connected-target control sources."""
    directory = fixture_root / "connector-generic-power-input-all-open-unanchored-native"
    return {
        "generic-power-input-all-open-unanchored-fault": directory / "fault.kicad_sch",
        "generic-power-input-all-open-unanchored-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-input-all-open-unanchored-fault": (
            "de7f290e02297f9f45ec23ac9d293240b72538793557c214e291fb503797c09a"
        ),
        "generic-power-input-all-open-unanchored-control": (
            "27b8007741826464ea934199dcafc83b6b9f4e929b0b21154a73fdebe0af14ce"
        ),
    }
)

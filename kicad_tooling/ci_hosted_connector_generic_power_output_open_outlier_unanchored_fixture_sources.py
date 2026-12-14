"""Synthetic native sources for unanchored partial-open power-output review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the unanchored partial-open fault and all-assigned control."""
    directory = fixture_root / "connector-generic-power-output-open-outlier-unanchored-native"
    return {
        "generic-power-output-open-outlier-unanchored-fault": directory / "fault.kicad_sch",
        "generic-power-output-open-outlier-unanchored-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-output-open-outlier-unanchored-fault": (
            "f4de123fc1bb473fa902e4dda606fa65874896dc1c1a643791bedb5831ec854c"
        ),
        "generic-power-output-open-outlier-unanchored-control": (
            "d0d42adbb57bcbd914df4e6dedb371757a5216ba14bf8120e90ce9f7553479d6"
        ),
    }
)

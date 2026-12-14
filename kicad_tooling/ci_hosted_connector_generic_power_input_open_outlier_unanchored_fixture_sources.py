"""Synthetic native sources for unanchored partial-open power-input review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the unanchored partial-open fault and common-net control."""
    directory = fixture_root / "connector-generic-power-input-open-outlier-unanchored-native"
    return {
        "generic-power-input-open-outlier-unanchored-fault": directory / "fault.kicad_sch",
        "generic-power-input-open-outlier-unanchored-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-input-open-outlier-unanchored-fault": (
            "dcce28611aff9986d3dfcda3bb8dbac6af77ee83efbd1d0c36a13e901995ad44"
        ),
        "generic-power-input-open-outlier-unanchored-control": (
            "fc9f6eb1a0258a1ea5d46c257f4f9d57bf6074a889eaddd42432015de7a86571"
        ),
    }
)

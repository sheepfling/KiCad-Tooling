"""Synthetic native sources for unanchored generic connector power-output review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the unanchored fault and connected-target control sources."""
    directory = fixture_root / "connector-generic-power-output-all-open-unanchored-native"
    return {
        "generic-power-output-all-open-unanchored-fault": directory / "fault.kicad_sch",
        "generic-power-output-all-open-unanchored-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-output-all-open-unanchored-fault": (
            "3b93fa96cbdc3b1ce37dc229cb013a12e2d10c8f940c6755a0f922ea4b6e32eb"
        ),
        "generic-power-output-all-open-unanchored-control": (
            "91f1ca69fa64e7145a254f75c1f84274cb124bdcab9ed8aa0844753a681a0dca"
        ),
    }
)

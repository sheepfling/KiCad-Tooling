"""Synthetic native sources for generic power-input open-outlier review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the partial-open fault and all-assigned control sources."""
    directory = fixture_root / "connector-generic-power-input-open-outlier-native"
    return {
        "generic-power-input-open-outlier-fault": directory / "fault.kicad_sch",
        "generic-power-input-open-outlier-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-input-open-outlier-fault": (
            "85fca1e7a5b8ea15db853c209a8b10f719c751547a9546605cd21c63a3230cc0"
        ),
        "generic-power-input-open-outlier-control": (
            "e1b1f4921f434ab832abee01546842864545a495bb9a699043e655e95abf5ad0"
        ),
    }
)

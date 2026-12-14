"""Synthetic native sources for generic power-output open-outlier review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the partial-open fault and all-assigned control sources."""
    directory = fixture_root / "connector-generic-power-output-open-outlier-native"
    return {
        "generic-power-output-open-outlier-fault": directory / "fault.kicad_sch",
        "generic-power-output-open-outlier-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-output-open-outlier-fault": (
            "bde544e319a83fa1578cc3d113b009046a104bd40ee42b5a8b5fe6b8cb7389a2"
        ),
        "generic-power-output-open-outlier-control": (
            "c85fbeaa38e2be1c5fa9a74c6b468ea814cda0aa4dd52e25a7ee1b9718f1e687"
        ),
    }
)

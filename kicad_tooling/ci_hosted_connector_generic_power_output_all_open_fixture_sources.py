"""Synthetic native sources for generic connector power-output all-open review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the generic-power-output fault and common-net control."""
    directory = fixture_root / "connector-generic-power-output-all-open-native"
    return {
        "generic-power-output-all-open-fault": directory / "fault.kicad_sch",
        "generic-power-output-all-open-control": directory / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "generic-power-output-all-open-fault": (
            "df0ed44fa953efd44e868af7f8def26a743bbe13270e2bbbcc03bf0edf326d52"
        ),
        "generic-power-output-all-open-control": (
            "7efd2f8ad345eec10839d7587f59d1ea0bf4af60aedd4eddac66d56ea1239a4a"
        ),
    }
)

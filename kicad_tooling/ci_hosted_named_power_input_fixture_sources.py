"""Native schematic sources and hashes for named power-input peer fixtures."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def named_power_input_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the unanchored named power-input fault and control sources."""
    root = fixture_root / "connector-footprint-named-power-input-unanchored-divergence-native"
    return {
        "footprint-alias-named-power-input-unanchored-divergence-fault": root / "fault.kicad_sch",
        "footprint-alias-named-power-input-unanchored-divergence-control": root
        / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "footprint-alias-named-power-input-unanchored-divergence-fault": "f18520a209118b68e165c4847f13f9bfde1619ef87c5bf208a5ed477a7dd2811",
        "footprint-alias-named-power-input-unanchored-divergence-control": "a20e40cc502793962b5ac72df03e954a2aeb2f451a5378bb326ef0d3efd51552",
    }
)

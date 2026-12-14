"""Native schematic sources and hashes for named power-input peer fixtures."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def named_power_input_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the unanchored named power-input fault and control sources."""
    root = fixture_root / "connector-footprint-named-power-input-unanchored-divergence-native"
    open_root = fixture_root / "connector-footprint-named-power-input-unanchored-open-native"
    return {
        "footprint-alias-named-power-input-unanchored-divergence-fault": root / "fault.kicad_sch",
        "footprint-alias-named-power-input-unanchored-divergence-control": root
        / "control.kicad_sch",
        "footprint-alias-named-power-input-unanchored-three-peer-fault": root
        / "three-peer-fault.kicad_sch",
        "footprint-alias-named-power-input-unanchored-three-peer-control": root
        / "three-peer-control.kicad_sch",
        "footprint-alias-named-power-input-unanchored-open-fault": open_root / "fault.kicad_sch",
        "footprint-alias-named-power-input-unanchored-open-control": open_root
        / "control.kicad_sch",
        "footprint-alias-named-power-input-unanchored-open-three-peer-fault": (
            open_root / "three-peer-fault.kicad_sch"
        ),
        "footprint-alias-named-power-input-unanchored-open-three-peer-control": (
            open_root / "three-peer-control.kicad_sch"
        ),
    }


SOURCE_HASHES = MappingProxyType(
    {
        "footprint-alias-named-power-input-unanchored-divergence-fault": (
            "f18520a209118b68e165c4847f13f9bfde1619ef87c5bf208a5ed477a7dd2811"
        ),
        "footprint-alias-named-power-input-unanchored-divergence-control": (
            "a20e40cc502793962b5ac72df03e954a2aeb2f451a5378bb326ef0d3efd51552"
        ),
        "footprint-alias-named-power-input-unanchored-three-peer-fault": (
            "8301e56e74b640830f2bdc3b025478d33f80c07500d40521b3f98e2e76f38a80"
        ),
        "footprint-alias-named-power-input-unanchored-three-peer-control": (
            "f24050e90b459f0372f7bdecd4eced42478d8de14e24a16c32aa5b02a5d3c1ef"
        ),
        "footprint-alias-named-power-input-unanchored-open-fault": (
            "a09fbafe17b08e7a5154b2a1d246029ebbf896b1fc6b5167fb7a1c726421c787"
        ),
        "footprint-alias-named-power-input-unanchored-open-control": (
            "e75c24912d8871f94dc0daee8a291202ffbb398ef8c03b2a865168673be4c4f8"
        ),
        "footprint-alias-named-power-input-unanchored-open-three-peer-fault": (
            "e5e300d63fafad716f622d7cc22be213a8a9548a952732418f9d04a65a2d0ec6"
        ),
        "footprint-alias-named-power-input-unanchored-open-three-peer-control": (
            "39039a0474fab7d248e043dc1f5961164b5e8994d67a8ec073dfefcf2fe2ac7b"
        ),
    }
)

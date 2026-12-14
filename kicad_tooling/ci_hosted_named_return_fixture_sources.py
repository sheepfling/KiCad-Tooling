"""Native schematic sources and hashes for named return peer fixtures."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def named_return_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the two-peer and three-peer named return fault/control sources."""
    root = fixture_root / "connector-footprint-named-return-divergence-native"
    return {
        "footprint-alias-named-return-divergence-fault": root / "fault.kicad_sch",
        "footprint-alias-named-return-divergence-control": root / "control.kicad_sch",
        "footprint-alias-named-return-three-peer-fault": root / "three-peer-fault.kicad_sch",
        "footprint-alias-named-return-three-peer-control": root / "three-peer-control.kicad_sch",
        "footprint-alias-named-return-three-peer-open-fault": (
            root / "three-peer-open-return-fault.kicad_sch"
        ),
    }


SOURCE_HASHES = MappingProxyType(
    {
        "footprint-alias-named-return-divergence-fault": (
            "d456e780726dfcdb0fd347e371254ae4627d35a59efe54307beeb01ae77eb5c2"
        ),
        "footprint-alias-named-return-divergence-control": (
            "8c4ca2961ed18776b4a26c76dafafb9e980736b1d0a47c7408130436fc9e7af4"
        ),
        "footprint-alias-named-return-three-peer-fault": (
            "e660e07659ff2403110e1ee10bf1b2380b63a266a2cdc2c6cef876f51f4cfc9e"
        ),
        "footprint-alias-named-return-three-peer-control": (
            "5115a6e1a0d4d50e162dbd67fff989918a893c7763f48a83866f346c8b74a7cf"
        ),
        "footprint-alias-named-return-three-peer-open-fault": (
            "87dee401fec65dc3d2a531346590743b8fdf24cfc3aea34c7ed2874da29d7df8"
        ),
    }
)

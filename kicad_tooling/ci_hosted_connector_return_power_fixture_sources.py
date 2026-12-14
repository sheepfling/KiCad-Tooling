"""Source paths and reviewed hashes for connector power-name fixtures."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def connector_return_power_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the channel and numbered negative rail fixture paths."""
    return {
        "channel-power-fault": fixture_root / "cohort-channel-power-names/fault.kicad_sch",
        "channel-power-control": fixture_root / "cohort-channel-power-names/control.kicad_sch",
        "negative-numbered-power-fault": fixture_root
        / "negative-numbered-power-rails/fault.kicad_sch",
        "negative-numbered-power-control": fixture_root
        / "negative-numbered-power-rails/control.kicad_sch",
    }


CONNECTOR_RETURN_POWER_FIXTURE_SOURCE_HASHES = MappingProxyType(
    {
        "channel-power-fault": "d6a52dd120801e0bf5776e82421ceb64670b26a9ace28afafd89b608a61aabb3",
        "channel-power-control": "37c7c28963b530a679cd3dc2087a4fa3b5d97dda52250332556406c66b9e1fc7",
        "negative-numbered-power-fault": "efd12982e8dfb4ee93cbb6888dae821ba0a26a9a3bfa3411a3f8c1b5c93bf16e",
        "negative-numbered-power-control": "73b371ae8c83e505c7e58ae946a4cf2b448e20c4d022b1c4927ec734c481d103",
    }
)

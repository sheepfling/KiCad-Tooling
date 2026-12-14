"""Source paths and digests for unanchored exact-part connector fixtures."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the tooling-owned mixed-open fault and metadata control."""
    root = fixture_root / "connector-peer-pin-metadata-open-without-anchor-native"
    return {
        "peer-pin-metadata-open-without-anchor-fault": root / "fault.kicad_sch",
        "peer-pin-metadata-open-without-anchor-control": root / "control.kicad_sch",
    }


SOURCE_HASHES = MappingProxyType(
    {
        "peer-pin-metadata-open-without-anchor-fault": (
            "ac768f280d35819f6ef142f9b83097cf17a9f05bb4002f6aa9eff0bfcd617454"
        ),
        "peer-pin-metadata-open-without-anchor-control": (
            "0dd07bbab998a4fc5f29cd608e04ed2534a077350b35c78e6446bbf81a9ba53d"
        ),
    }
)

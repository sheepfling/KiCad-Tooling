"""Synthetic native sources for connector peer pin inventory variance."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the inventory-difference fault and unchanged inventory control."""
    return {
        "peer-pin-inventory-variance-fault": (
            fixture_root / "connector-peer-pin-inventory-variance-native/fault.kicad_sch"
        ),
        "peer-pin-inventory-variance-control": (
            fixture_root
            / "connector-peer-pin-metadata-open-without-anchor-native/control.kicad_sch"
        ),
    }


SOURCE_HASHES = MappingProxyType(
    {
        "peer-pin-inventory-variance-fault": (
            "8d218f60938f6b93cd4da6dae3d9e17cc505fefc5c411f7704d662d17db12d12"
        ),
        "peer-pin-inventory-variance-control": (
            "0dd07bbab998a4fc5f29cd608e04ed2534a077350b35c78e6446bbf81a9ba53d"
        ),
    }
)

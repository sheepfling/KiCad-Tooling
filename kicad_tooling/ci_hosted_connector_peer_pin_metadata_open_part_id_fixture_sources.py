"""Synthetic native sources for exact-part connector metadata-open review."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def connector_peer_pin_metadata_open_part_id_fixture_sources(
    fixture_root: Path,
) -> dict[str, Path]:
    """Return the synthetic mixed-open fault and matching-metadata control."""
    root = fixture_root / "connector-peer-metadata-open-part-id-native"
    return {
        "peer-pin-metadata-open-part-id-fault": root / "fault.kicad_sch",
        "peer-pin-metadata-open-part-id-control": root / "control.kicad_sch",
    }


CONNECTOR_PEER_PIN_METADATA_OPEN_PART_ID_SOURCE_HASHES = MappingProxyType(
    {
        "peer-pin-metadata-open-part-id-fault": (
            "e26cc6b8a9fc276f1f3a596697377baa88a37f3c22cc2bacdc63ccb198d035ca"
        ),
        "peer-pin-metadata-open-part-id-control": (
            "beadb40a120d96a71c5264185b08e1dfa97e0e7582e08097598fea7597a14f65"
        ),
    }
)

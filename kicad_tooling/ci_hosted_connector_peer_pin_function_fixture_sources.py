"""Synthetic native sources and reviewed hashes for peer function metadata."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType


def connector_peer_pin_function_fixture_sources(fixture_root: Path) -> dict[str, Path]:
    """Return the peer function metadata fault and valid-control schematics."""
    root = fixture_root / "connector-peer-pin-function-metadata-native"
    return {
        "peer-function-metadata-fault": root / "generic-function-peer-fault.kicad_sch",
        "peer-function-metadata-control": root / "metadata-matched-control.kicad_sch",
    }


CONNECTOR_PEER_PIN_FUNCTION_FIXTURE_SOURCE_HASHES = MappingProxyType(
    {
        "peer-function-metadata-fault": (
            "56118298a9cd7a567bfb4df115cf0b6f5fe7c64a3de2ad4984b28f3c10d2152e"
        ),
        "peer-function-metadata-control": (
            "389c91306af19802373ee42ef5aebc8064e4a8e21b9c7758e916e658239a6469"
        ),
    }
)

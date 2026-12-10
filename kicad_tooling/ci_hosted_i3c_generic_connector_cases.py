"""Source registry for synthetic generic I3C connector fixtures."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_support import tooling_checkout_root

I3C_GENERIC_CONNECTOR_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "f5080a40c5dd72d186bd9578eb73ffa16a27094008adf1af7066f81b3a5650b6",
        "fault": "117111097b15aacc24cb5984dc9b7a86dd688d4274e7f2691473f9e4131a539c",
    }
)


def i3c_generic_connector_fixture_sources() -> dict[str, Path]:
    """Return the tooling-owned generic-contact fault and named-role control."""
    fixture_root = (
        tooling_checkout_root() / "tests/fixtures/design_lint/i3c-generic-connector-native"
    )
    return {
        "fault": fixture_root / "fault.kicad_sch",
        "control": fixture_root / "control.kicad_sch",
    }

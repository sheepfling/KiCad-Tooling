"""Source registry for synthetic debug generic-connector fixtures."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_support import tooling_checkout_root

DEBUG_GENERIC_CONNECTOR_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "fault": "f45d2689b7311c5f25399f7c7be09ad4bbf2b67ed825ae13f30a0e81c2a6e3ef",
        "control": "093cf77fcd101072471a3e8d211bbd60d3d6b479d7b803b98b63fbb6fecb1ad5",
    }
)


def debug_generic_connector_fixture_sources() -> dict[str, Path]:
    """Return the tooling-owned generic-contact fault and named-role controls."""
    fixture_root = (
        tooling_checkout_root() / "tests/fixtures/design_lint/debug-generic-connector-native"
    )
    return {
        "fault": fixture_root / "fault.kicad_sch",
        "control": fixture_root / "control.kicad_sch",
    }

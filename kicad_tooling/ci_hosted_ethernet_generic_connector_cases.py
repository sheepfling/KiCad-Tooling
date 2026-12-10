"""Source registry for synthetic Ethernet generic-connector native fixtures."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_support import tooling_checkout_root

ETHERNET_GENERIC_CONNECTOR_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "fault": "9eea047a6ec818b087bd669223dc1e69bec588d4ce1eef708952fca99bc0da91",
        "control": "9f62f3ee574d99d9f9c67ba00fea11ce2ce5a2d920e091d4eabb80be17dc4703",
    }
)


def ethernet_generic_connector_fixture_sources() -> dict[str, Path]:
    """Return the tooling-owned generic-contact fault and named-role controls."""
    fixture_root = (
        tooling_checkout_root() / "tests/fixtures/design_lint/ethernet-generic-connector-native"
    )
    return {
        "fault": fixture_root / "fault.kicad_sch",
        "control": fixture_root / "control.kicad_sch",
    }

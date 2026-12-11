"""Source registry for synthetic generic-connector I3C native fixtures."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from .ci_hosted_support import tooling_checkout_root

I3C_GENERIC_CONNECTOR_SOURCE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "control": "42156e2b834dc9fd67d467d4daadbc13f9bd375af0235bb534375ffdbc7279ea",
        "fault": "e71a58671d347b40a1f98ff44ad49d9dd5b607c8a869027c16a03123ae51eb5b",
    }
)


def i3c_generic_connector_fixture_sources() -> dict[str, Path]:
    """Return the tooling-owned generic I3C connector fault and control schematics."""
    fixture_root = (
        tooling_checkout_root() / "tests/fixtures/design_lint/i3c-generic-connector-native"
    )
    return {
        "fault": fixture_root / "fault.kicad_sch",
        "control": fixture_root / "control.kicad_sch",
    }

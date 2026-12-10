"""Keep Ethernet generic-connector native fixtures local and hash-pinned."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_ethernet_generic_connector_cases import (
    ETHERNET_GENERIC_CONNECTOR_SOURCE_HASHES,
    ethernet_generic_connector_fixture_sources,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


@pytest.mark.design_lint_rule(rule_id="bus.ethernet_generic_connector_pair_review")
def test_native_source_registry_is_hash_pinned_and_local() -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint/ethernet-generic-connector-native"
    sources = ethernet_generic_connector_fixture_sources()

    assert set(sources) == {"fault", "control"}
    assert all(path.resolve().is_relative_to(fixture_root.resolve()) for path in sources.values())
    assert {
        case: hashlib.sha256(path.read_bytes()).hexdigest() for case, path in sources.items()
    } == ETHERNET_GENERIC_CONNECTOR_SOURCE_HASHES


def test_native_source_hash_registry_is_read_only() -> None:
    assert isinstance(ETHERNET_GENERIC_CONNECTOR_SOURCE_HASHES, Mapping)
    with pytest.raises(TypeError):
        ETHERNET_GENERIC_CONNECTOR_SOURCE_HASHES["extra"] = "unused"  # type: ignore[index]

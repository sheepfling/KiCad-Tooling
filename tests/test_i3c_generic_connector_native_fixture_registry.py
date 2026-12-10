"""Keep I3C generic-connector native fixtures local and hash-pinned."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_i3c_generic_connector_cases import (
    I3C_GENERIC_CONNECTOR_SOURCE_HASHES,
    i3c_generic_connector_fixture_sources,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


@pytest.mark.design_lint_rule(rule_id="bus.i3c_generic_connector_pair_review")
def test_native_source_registry_is_hash_pinned_and_local() -> None:
    fixture_root = Path(__file__).parent / "fixtures/design_lint/i3c-generic-connector-native"
    sources = i3c_generic_connector_fixture_sources()

    assert set(sources) == {"fault", "control"}
    assert all(path.resolve().is_relative_to(fixture_root.resolve()) for path in sources.values())
    assert {
        case: hashlib.sha256(path.read_bytes()).hexdigest() for case, path in sources.items()
    } == I3C_GENERIC_CONNECTOR_SOURCE_HASHES


def test_native_source_hash_registry_is_read_only() -> None:
    assert isinstance(I3C_GENERIC_CONNECTOR_SOURCE_HASHES, Mapping)
    with pytest.raises(TypeError):
        I3C_GENERIC_CONNECTOR_SOURCE_HASHES["extra"] = "unused"  # type: ignore[index]

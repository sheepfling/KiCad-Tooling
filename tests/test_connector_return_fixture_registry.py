"""Keep the hosted connector native-source and typed-netlist registries aligned."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_fixture_sources import (
    CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES,
    connector_return_fixture_sources,
)
from kicad_tooling.hwrepo.evidence import digest
from tests.connector_return_fixture_support import connector_return_fixture_contracts

# These cases rely on native footprint aliases, shield-pin metadata, exact
# peer pin inventories, or native symbol metadata and currently have
# exact-version source coverage only.
_NATIVE_ONLY_CONNECTOR_CASES = frozenset(
    {
        "global-local-name-control",
        "global-local-name-fault",
        "named-single-pin-control",
        "named-single-pin-fault",
        "named-single-pin-generated",
        "net-label-typo-control",
        "net-label-typo-fault",
        "net-name-collision-control",
        "net-name-collision-fault",
        "power-separation-control",
        "power-separation-fault",
        "connected-component-shield-pin-control",
        "footprint-alias-named-passive-unanchored-divergence-control",
        "footprint-alias-named-passive-unanchored-divergence-fault",
        "footprint-alias-named-power-input-unanchored-divergence-control",
        "footprint-alias-named-power-input-unanchored-divergence-fault",
        "footprint-alias-named-power-input-unanchored-open-control",
        "footprint-alias-named-power-input-unanchored-open-fault",
        "footprint-alias-named-power-input-unanchored-open-three-peer-control",
        "footprint-alias-named-power-input-unanchored-open-three-peer-fault",
        "footprint-alias-named-power-input-unanchored-three-peer-control",
        "footprint-alias-named-power-input-unanchored-three-peer-fault",
        "footprint-alias-named-power-output-unanchored-divergence-control",
        "footprint-alias-named-power-output-unanchored-divergence-fault",
        "footprint-alias-named-power-output-unanchored-open-control",
        "footprint-alias-named-power-output-unanchored-open-fault",
        "footprint-alias-named-return-divergence-control",
        "footprint-alias-named-return-divergence-fault",
        "footprint-alias-named-return-three-peer-control",
        "footprint-alias-named-return-three-peer-fault",
        "footprint-alias-named-return-three-peer-open-fault",
        "footprint-alias-named-signal-unanchored-all-open-control",
        "footprint-alias-named-signal-unanchored-all-open-fault",
        "footprint-alias-named-signal-unanchored-divergence-control",
        "footprint-alias-named-signal-unanchored-divergence-fault",
        "footprint-alias-named-signal-unanchored-open-control",
        "footprint-alias-named-signal-unanchored-open-fault",
        "generic-power-input-all-open-control",
        "generic-power-input-all-open-fault",
        "generic-power-input-all-open-unanchored-control",
        "generic-power-input-all-open-unanchored-fault",
        "generic-power-input-open-outlier-control",
        "generic-power-input-open-outlier-fault",
        "generic-power-input-open-outlier-unanchored-control",
        "generic-power-input-open-outlier-unanchored-fault",
        "generic-power-output-all-open-control",
        "generic-power-output-all-open-fault",
        "generic-power-output-all-open-unanchored-control",
        "generic-power-output-all-open-unanchored-fault",
        "generic-power-output-open-outlier-control",
        "generic-power-output-open-outlier-fault",
        "generic-power-output-open-outlier-unanchored-control",
        "generic-power-output-open-outlier-unanchored-fault",
        "mapped-cross-return",
        "mapped-cross-supply",
        "mapped-named-power-open",
        "mapped-named-return-split",
        "mapped-named-supply-split",
        "peer-function-metadata-control",
        "peer-function-metadata-fault",
        "peer-pin-inventory-variance-control",
        "peer-pin-inventory-variance-fault",
        "peer-pin-metadata-open-part-id-control",
        "peer-pin-metadata-open-part-id-fault",
        "peer-pin-metadata-open-without-anchor-control",
        "peer-pin-metadata-open-without-anchor-fault",
        "unconnected-component-shield-pin-fault",
    }
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


def test_hosted_connector_cases_have_typed_or_explicit_native_only_coverage() -> None:
    """Keep native-only sources explicit and typed fixtures source-bound."""
    fixture_root = Path(__file__).parent / "fixtures/design_lint"
    source_cases = connector_return_fixture_sources(fixture_root)
    typed_cases = connector_return_fixture_contracts()

    missing_typed = sorted(set(source_cases) - set(typed_cases))
    unknown_typed = sorted(set(typed_cases) - set(source_cases))
    unclassified = set(missing_typed) - _NATIVE_ONLY_CONNECTOR_CASES
    stale_native_only = _NATIVE_ONLY_CONNECTOR_CASES - set(missing_typed)
    assert not unclassified, (
        f"Hosted sources without a coverage classification: {sorted(unclassified)}"
    )
    assert not stale_native_only, (
        f"Native-only cases now have typed coverage: {sorted(stale_native_only)}"
    )
    assert not unknown_typed, f"Typed contracts without hosted sources: {unknown_typed}"
    assert set(source_cases) == set(CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES)
    assert {case: digest(source) for case, source in source_cases.items()} == dict(
        CONNECTOR_RETURN_FIXTURE_SOURCE_HASHES
    )

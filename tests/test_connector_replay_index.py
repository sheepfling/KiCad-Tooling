"""Connector replay shares its native assignment index with identity checks."""

import pytest

from kicad_tooling.hwrepo import connector_coverage_replay, connector_native_identity
from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from tests.design_lint_fixtures.connector_coverage import (
    interface_record,
    inventory_review,
    observed_connector,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


def test_replay_builds_one_assignment_index(monkeypatch: pytest.MonkeyPatch) -> None:
    observed = observed_connector()
    coverage = evaluate(
        observed,
        ("debug-port",),
        (
            ConnectorInterfaceReview(
                reference="J1",
                disposition="interface",
                basis="Synthetic reviewed pinout",
                interface_id="debug-port",
                pin_map={"1": "1", "2": "2"},
                unlisted_pin_reasons={"3": "Synthetic mechanical contact"},
            ),
        ),
        interfaces={"debug-port": interface_record()},
        interface_catalog_sha256="9" * 64,
        inventory_review=inventory_review(),
    )
    original = connector_coverage_replay.netlist_pin_net_assignments
    calls = 0

    def indexed(source):
        nonlocal calls
        calls += 1
        return original(source)

    def unexpected_index(_source):
        raise AssertionError("Identity must reuse the replay assignment index")

    monkeypatch.setattr(connector_coverage_replay, "netlist_pin_net_assignments", indexed)
    monkeypatch.setattr(connector_native_identity, "netlist_pin_net_assignments", unexpected_index)
    result = connector_coverage_replay.source_matched_connector_pin_evidence(observed, coverage)
    assert set(result) == {"J1.1", "J1.2"}
    assert calls == 1

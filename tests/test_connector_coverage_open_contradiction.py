"""Reject contradictory native open and assigned connector pin evidence."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import (
    evaluate,
    source_matched_connector_pin_evidence,
)
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.design_lint import evaluate as evaluate_lint
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.models import ContractCoachReport
from tests.design_lint_fixtures.connector_coverage import (
    interface_record,
    inventory_review,
    observed_connector,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]


def _review() -> ConnectorInterfaceReview:
    return ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic connector pinout",
        interface_id="debug-port",
        pin_map={"1": "1", "2": "2"},
        unlisted_pin_reasons={"3": "Synthetic mechanical contact"},
    )


def _coverage():
    return evaluate(
        observed_connector(),
        ("debug-port",),
        (_review(),),
        interfaces={"debug-port": interface_record()},
        interface_catalog_sha256="9" * 64,
        inventory_review=inventory_review(),
    )


def test_assigned_and_explicitly_open_pin_makes_coverage_incomplete() -> None:
    observed = observed_connector().model_copy(update={"unconnected_nets": {"open": ("J1.1",)}})
    coverage = evaluate(
        observed,
        ("debug-port",),
        (_review(),),
        interfaces={"debug-port": interface_record()},
        interface_catalog_sha256="9" * 64,
        inventory_review=inventory_review(),
    )
    assert coverage.status == "INCOMPLETE"
    assert "both assigned and explicitly unconnected" in coverage.entries[0].issues[0]
    assert not source_matched_connector_pin_evidence(observed, _coverage())
    report = evaluate_lint(
        "synthetic",
        ContractCoachReport(status="READY_FOR_REVIEW", project_id="synthetic", observed=observed),
        DesignLintPolicy(),
        connector_coverage=coverage,
    )
    assert report.status == "REVIEW"
    assert any("Complete connector interface coverage" in action for action in report.next_actions)


def test_unlisted_contact_contradiction_cannot_validate_a_mapped_peer() -> None:
    observed = observed_connector().model_copy(
        update={"nets": {"TX": ("J1.1", "J1.3")}, "unconnected_nets": {"open": ("j1.3",)}}
    )
    assert not source_matched_connector_pin_evidence(observed, _coverage())


def test_unrelated_open_pin_and_normal_unassigned_contact_are_controls() -> None:
    observed = observed_connector().model_copy(
        update={"unconnected_nets": {"open": ("J2.1", "J1.2")}}
    )
    coverage = _coverage()
    assert coverage.status == "COMPLETE"
    assert set(source_matched_connector_pin_evidence(observed, coverage)) == {"J1.1", "J1.2"}


def test_multiple_native_nets_make_connector_coverage_incomplete() -> None:
    observed = observed_connector().model_copy(update={"nets": {"TX": ("J1.1",), "RX": ("j1.1",)}})
    coverage = evaluate(
        observed,
        ("debug-port",),
        (_review(),),
        interfaces={"debug-port": interface_record()},
        interface_catalog_sha256="9" * 64,
        inventory_review=inventory_review(),
    )
    assert coverage.status == "INCOMPLETE"
    assert "multiple net assignments" in coverage.entries[0].issues[0]
    assert not source_matched_connector_pin_evidence(observed, _coverage())


def test_duplicate_nodes_on_same_net_do_not_imply_distinct_assignments() -> None:
    observed = observed_connector().model_copy(update={"nets": {"TX": ("J1.1", "J1.1")}})
    coverage = evaluate(
        observed,
        ("debug-port",),
        (_review(),),
        interfaces={"debug-port": interface_record()},
        interface_catalog_sha256="9" * 64,
        inventory_review=inventory_review(),
    )
    assert coverage.status == "COMPLETE"
    assert source_matched_connector_pin_evidence(observed, coverage)

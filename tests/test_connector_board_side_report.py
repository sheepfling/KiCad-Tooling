"""Saved endpoint findings must agree with retained connector and net evidence."""

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_connector_board_side import (
    validate_connector_board_side_findings,
)
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    observed_link,
)

RULE_ID = "connector.board_side_endpoint_missing"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_saved_endpoint_evidence_rejects_changed_contact_or_net() -> None:
    roles = ("signal", "supply", "return")
    observed = observed_link(roles)
    coverage = connector_coverage(roles, observed=observed)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy(), connector_coverage=coverage)
    snapshot = capture_connectivity_snapshot(
        "synthetic", observed, {"source.kicad_sch": "b" * 64}, "a" * 64, "10.0.0", "synthetic"
    )
    finding = next(f for f in report.findings if f.rule_id == RULE_ID)
    validate_connector_board_side_findings(coverage, snapshot, (finding,))
    bad = finding.model_copy(update={"evidence": {**finding.evidence, "net": ("WRONG",)}})
    with pytest.raises(ValueError, match="retained interface"):
        validate_connector_board_side_findings(coverage, snapshot, (bad,))
    with pytest.raises(ValueError, match="unique contacts"):
        validate_connector_board_side_findings(coverage, snapshot, (finding, finding))
    with pytest.raises(ValueError, match="complete interface"):
        validate_connector_board_side_findings(None, snapshot, (finding,))
    pin = finding.evidence["contact"][0]
    state = snapshot.pin_states[pin].model_copy(update={"net": "WRONG"})
    altered = snapshot.model_copy(update={"pin_states": {**snapshot.pin_states, pin: state}})
    with pytest.raises(ValueError, match="native connectivity"):
        validate_connector_board_side_findings(coverage, altered, (finding,))


def test_endpoint_fingerprint_cannot_be_reused_for_a_changed_subject() -> None:
    roles = ("signal", "supply", "return")
    observed = observed_link(roles)
    coverage = connector_coverage(roles, observed=observed)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy(), connector_coverage=coverage)
    finding = next(f for f in report.findings if f.rule_id == RULE_ID)
    altered = finding.model_copy(update={"subject": "A different contact"})
    with pytest.raises(ValueError, match="fingerprint must match"):
        validate_connector_board_side_findings(coverage, None, (altered,))


def test_supply_endpoint_rejects_changed_native_peer_membership() -> None:
    roles = ("signal", "supply", "return")
    observed = observed_link(roles)
    coverage = connector_coverage(roles, observed=observed)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy(), connector_coverage=coverage)
    snapshot = capture_connectivity_snapshot(
        "synthetic", observed, {"source.kicad_sch": "b" * 64}, "a" * 64, "10.0.0", "synthetic"
    )
    finding = next(f for f in report.findings if f.rule_id == RULE_ID)
    pin = finding.evidence["contact"][0]
    state = snapshot.pin_states[pin].model_copy(update={"peers": ("U99.1",)})
    changed = snapshot.model_copy(update={"pin_states": {**snapshot.pin_states, pin: state}})
    with pytest.raises(ValueError, match="native connectivity"):
        validate_connector_board_side_findings(coverage, changed, (finding,))

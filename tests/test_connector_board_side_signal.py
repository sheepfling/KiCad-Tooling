"""Synthetic mapped signal contacts without a fitted board endpoint."""

import pytest

from kicad_tooling.hwrepo.connector_board_side_signal import connector_signal_board_side_candidates
from tests.test_connector_board_side_contacts import _source

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id="connector.signal_board_side_endpoint_missing"),
]


def _signal_source(*, board=False):
    observed, _ = _source(board=board)
    from tests.design_lint_fixtures.connector_return_distribution import connector_coverage

    roles = ("signal", "supply", "return")
    return observed, connector_coverage(roles, observed=observed)


def test_signal_without_board_endpoint_requests_review():
    observed, coverage = _signal_source()
    found = connector_signal_board_side_candidates(observed, coverage)
    assert [item.evidence["contact"] for item in found] == [("J1.1",)]


def test_fitted_signal_endpoint_clears_review():
    observed, coverage = _signal_source(board=True)
    observed = observed.model_copy(update={"nets": {**observed.nets, "SIGNAL": ("J1.1", "U1.1")}})
    assert not connector_signal_board_side_candidates(observed, coverage)


def test_unknown_and_stale_peers_do_not_trigger():
    observed, coverage = _signal_source()
    unknown = observed.model_copy(update={"nets": {**observed.nets, "SIGNAL": ("J1.1", "U9.1")}})
    assert not connector_signal_board_side_candidates(unknown, coverage)
    stale = observed.model_copy(update={"nets": {"OTHER": ("J1.1",)}})
    assert not connector_signal_board_side_candidates(stale, coverage)


def test_retained_signal_finding_rejects_changed_role_and_duplicate_contact():
    from kicad_tooling.hwrepo.design_lint import evaluate
    from kicad_tooling.hwrepo.design_lint_report_connector_board_side import (
        validate_connector_board_side_findings,
    )
    from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy

    observed, coverage = _signal_source()
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy(), connector_coverage=coverage)
    finding = next(
        item
        for item in report.findings
        if item.rule_id == "connector.signal_board_side_endpoint_missing"
    )
    altered = finding.model_copy(update={"evidence": {**finding.evidence, "role": ("return",)}})
    with pytest.raises(ValueError, match="match retained interface evidence"):
        validate_connector_board_side_findings(coverage, None, (altered,))
    with pytest.raises(ValueError, match="unique contacts"):
        validate_connector_board_side_findings(coverage, None, (finding, finding))


def test_retained_signal_finding_rejects_changed_native_peers():
    from kicad_tooling.hwrepo.design_lint import evaluate
    from kicad_tooling.hwrepo.design_lint_connectivity_snapshot import capture_connectivity_snapshot
    from kicad_tooling.hwrepo.design_lint_report_connector_board_side import (
        validate_connector_board_side_findings,
    )
    from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy

    observed, coverage = _signal_source(board=True)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic", coach, DesignLintPolicy(), connector_coverage=coverage)
    finding = next(
        item
        for item in report.findings
        if item.rule_id == "connector.signal_board_side_endpoint_missing"
    )
    connected = observed.model_copy(update={"nets": {**observed.nets, "SIGNAL": ("J1.1", "U1.1")}})
    snapshot = capture_connectivity_snapshot(
        "synthetic",
        connected,
        {"board.kicad_sch": "b" * 64},
        "a" * 64,
        "10.0.0",
        "registry.invalid/kicad:10.0.0@sha256:" + "a" * 64,
    )
    with pytest.raises(ValueError, match="native connectivity snapshot"):
        validate_connector_board_side_findings(coverage, snapshot, (finding,))

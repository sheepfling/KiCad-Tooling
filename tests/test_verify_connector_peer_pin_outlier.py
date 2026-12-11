"""Verify generic connector peer-contact outliers reach both project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, ValidationSummary
from tests.verify_design_lint_support import (
    check_ci_with_synthetic_connector_evidence,
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    verify_with_synthetic_connector_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
]

RULE_ID = "connector.peer_pin_assignment_outlier"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


def _assert_report(report: DesignLintReport, *, fault: bool) -> None:
    assert report.status == "REVIEW"
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    if not fault:
        assert findings == []
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == "Synthetic:Port pin 1"
    assert finding.evidence["J1.1"] == ("+5V",)
    assert finding.evidence["J2.1"] == ()
    assert finding.evidence["outlier_pins"] == ("J2.1",)
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_generic_peer_contact_reaches_verify_and_ci(synthetic_project: Path) -> None:
    scenario = "two-peer-open-generic-contact-fault"
    result = verify_with_synthetic_connector_evidence(synthetic_project, scenario=scenario)

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_report(result.design_lint, fault=True)

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project, "peer-contact-outlier-fault", scenario=scenario
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/peer-contact-outlier-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/peer-contact-outlier-fault/controller/design-lint.json",
        DesignLintReport,
    )
    _assert_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_generic_peer_contact_stays_quiet_but_unreviewed(
    synthetic_project: Path,
) -> None:
    scenario = "two-peer-common-generic-contact-control"
    result = verify_with_synthetic_connector_evidence(synthetic_project, scenario=scenario)

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_report(result.design_lint, fault=False)

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project, "peer-contact-outlier-control", scenario=scenario
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/peer-contact-outlier-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/peer-contact-outlier-control/controller/design-lint.json",
        DesignLintReport,
    )
    _assert_report(report, fault=False)

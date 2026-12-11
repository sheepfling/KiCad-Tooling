"""Verify named connector power-pin review reaches both project gates."""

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
    pytest.mark.power_lint,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(root, design_lint=connector_lint_policy())
    return root


def _assert_gate_report(report: DesignLintReport, *, fault: bool) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = {item.rule_id: item for item in report.findings}
    if fault:
        assert set(findings) == {"connector.unconnected_supply_pin"}
        assert findings["connector.unconnected_supply_pin"].subject == "J1.1: VBUS"
        assert findings["connector.unconnected_supply_pin"].evidence == {"J1.1": ()}
    else:
        assert "connector.unconnected_supply_pin" not in findings


@pytest.mark.design_lint_rule(rule_id="connector.unconnected_supply_pin")
def test_single_open_named_supply_pin_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="single-open-named-power-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_gate_report(result.design_lint, fault=True)

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-single-open-power-fault",
        scenario="single-open-named-power-fault",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-single-open-power-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/native-lint-single-open-power-fault/controller/design-lint.json",
        DesignLintReport,
    )
    _assert_gate_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id="connector.unconnected_supply_pin")
def test_assigned_single_named_supply_control_stays_quiet_but_unreviewed(
    synthetic_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="single-open-named-power-control",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_gate_report(result.design_lint, fault=False)

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-single-open-power-control",
        scenario="single-open-named-power-control",
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/native-lint-single-open-power-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project
        / "build/native-lint-single-open-power-control/controller/design-lint.json",
        DesignLintReport,
    )
    _assert_gate_report(report, fault=False)

"""Verify named connector return-pin review reaches both project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, ValidationSummary
from tests.verify_design_lint_support import (
    check_ci_with_synthetic_connector_evidence,
    verify_with_synthetic_connector_evidence,
)
from tests.verify_peer_power_pin_support import create_peer_power_pin_lint_project

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]

RULE_ID = "connector.unconnected_return_pin"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_peer_power_pin_lint_project(tmp_path / "repository")


def _assert_gate_report(report: DesignLintReport, *, fault: bool) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    if fault:
        assert len(findings) == 1
        assert findings[0].mode == "review"
        assert findings[0].disposition == "OPEN"
        assert findings[0].subject == "J1.1: GND"
        assert findings[0].evidence == {"J1.1": ()}
    else:
        assert findings == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_named_return_pin_reaches_verify_and_check_all(
    synthetic_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="single-open-named-return-fault",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_gate_report(result.design_lint, fault=True)

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-single-open-return-fault",
        scenario="single-open-named-return-fault",
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/native-lint-single-open-return-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_gate_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_assigned_named_return_control_stays_quiet_but_coverage_remains_undeclared(
    synthetic_project: Path,
) -> None:
    result = verify_with_synthetic_connector_evidence(
        synthetic_project,
        scenario="single-open-named-return-control",
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_gate_report(result.design_lint, fault=False)

    ci = check_ci_with_synthetic_connector_evidence(
        synthetic_project,
        "native-lint-single-open-return-control",
        scenario="single-open-named-return-control",
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/native-lint-single-open-return-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_gate_report(report, fault=False)

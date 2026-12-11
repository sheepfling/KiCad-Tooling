"""Verify footprint-alias all-open power-output review reaches project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, ValidationSummary
from tests.verify_peer_power_pin_support import (
    check_ci_with_peer_power_pin_evidence,
    create_peer_power_pin_lint_project,
    verify_peer_power_pin_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]

RULE_ID = "connector.footprint_named_power_output_all_open"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_peer_power_pin_lint_project(tmp_path / "repository")


def _assert_all_open_report(report: DesignLintReport, *, fault: bool) -> None:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    if not fault:
        assert findings == ()
        return

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2 (BIAS_OUT)"
    )
    assert finding.evidence["assignments"] == (
        "J1.2=<unassigned>",
        "J2.2=<unassigned>",
    )
    assert finding.evidence["pin_electrical_type"] == ("power_out",)
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "may be intentional" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_named_footprint_power_output_all_open_reaches_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-footprint-named-output-all-open",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_all_open_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-footprint-named-power-output-all-open-fault",
        scenario="connector-footprint-named-output-all-open",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = (
        synthetic_project / "build/connector-footprint-named-power-output-all-open-fault/controller"
    )
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_all_open_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_footprint_power_output_all_open_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-footprint-named-output-all-open",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_all_open_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-footprint-named-power-output-all-open-control",
        scenario="connector-footprint-named-output-all-open",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = (
        synthetic_project
        / "build/connector-footprint-named-power-output-all-open-control/controller"
    )
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_all_open_report(report, fault=False)

"""Verify named connector power-output pin review reaches both project gates."""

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

NAMED_POWER_OUTPUT_OPEN_RULE_ID = "connector.peer_power_output_open_assignment"
NAMED_POWER_OUTPUT_ALL_OPEN_RULE_ID = "connector.peer_power_output_named_all_open"
NAMED_POWER_OUTPUT_DIVERGENCE_RULE_ID = "connector.peer_power_output_named_assignment_divergence"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_peer_power_pin_lint_project(tmp_path / "repository")


def _assert_named_power_output_divergence_report(
    report: DesignLintReport,
    *,
    fault: bool,
) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(
        item for item in report.findings if item.rule_id == NAMED_POWER_OUTPUT_DIVERGENCE_RULE_ID
    )
    if not fault:
        assert findings == ()
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "PART_ID SYNTHETIC-POWER-OUTPUT-PEER pin 1 (BIAS_OUT): "
        "named connector power-output peer assignments diverge"
    )
    assert finding.evidence["J1.1"] == ("SYNTHETIC_RAIL_A",)
    assert finding.evidence["J2.1"] == ("SYNTHETIC_RAIL_B",)
    assert finding.evidence["distinct_net_assignments"] == (
        "J1.1=SYNTHETIC_RAIL_A",
        "J2.1=SYNTHETIC_RAIL_B",
    )
    assert "do not establish that the nets should be joined" in finding.message


def _assert_named_power_output_alias_open_report(
    report: DesignLintReport,
    *,
    fault: bool,
) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(
        item for item in report.findings if item.rule_id == NAMED_POWER_OUTPUT_OPEN_RULE_ID
    )
    if not fault:
        assert findings == ()
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "PART_ID SYNTHETIC-POWER-OUTPUT-PEER pin 1 (BIAS_OUT): "
        "named connector power-output peer assignment is open"
    )
    assert finding.evidence["J1.1"] == ("SYNTHETIC_RAIL_A",)
    assert finding.evidence["J2.1"] == ()
    assert finding.evidence["assigned_peer_pins"] == ("J1.1",)
    assert finding.evidence["open_peer_pins"] == ("J2.1",)
    assert "do not establish that the contacts should share a net" in finding.message


def _assert_named_power_output_all_open_report(
    report: DesignLintReport,
    *,
    fault: bool,
) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(
        item for item in report.findings if item.rule_id == NAMED_POWER_OUTPUT_ALL_OPEN_RULE_ID
    )
    if not fault:
        assert findings == ()
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "PART_ID SYNTHETIC-POWER-OUTPUT-PEER pin 1 (BIAS_OUT): "
        "named connector power-output peer pin is open everywhere"
    )
    assert finding.evidence["J1.1"] == ()
    assert finding.evidence["J2.1"] == ()
    assert finding.evidence["peer_identity_basis"] == ("part_id",)
    assert finding.evidence["peer_symbols"] == ("Synthetic:PortA", "Synthetic:PortB")
    assert "do not establish that an output contact is required" in finding.message


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_OUTPUT_OPEN_RULE_ID)
def test_named_power_output_open_alias_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-output-open",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_named_power_output_alias_open_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-output-open-fault",
        scenario="connector-named-output-open",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-output-open-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert report.status == "REVIEW"
    _assert_named_power_output_alias_open_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_OUTPUT_DIVERGENCE_RULE_ID)
def test_named_power_output_alias_divergence_reaches_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-output-divergence",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_named_power_output_divergence_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-output-divergence-fault",
        scenario="connector-named-output-divergence",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-output-divergence-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert report.status == "REVIEW"
    _assert_named_power_output_divergence_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_OUTPUT_DIVERGENCE_RULE_ID)
def test_common_named_power_output_alias_assignment_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-output-divergence",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_named_power_output_divergence_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-output-divergence-control",
        scenario="connector-named-output-divergence",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-output-divergence-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert report.status == "REVIEW"
    _assert_named_power_output_divergence_report(report, fault=False)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_OUTPUT_ALL_OPEN_RULE_ID)
def test_named_power_output_all_open_alias_reaches_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-output-all-open",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_named_power_output_all_open_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-output-all-open-fault",
        scenario="connector-named-output-all-open",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-output-all-open-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert report.status == "REVIEW"
    _assert_named_power_output_all_open_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_OUTPUT_ALL_OPEN_RULE_ID)
def test_common_named_power_output_all_open_alias_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-output-all-open",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_named_power_output_all_open_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-output-all-open-control",
        scenario="connector-named-output-all-open",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-output-all-open-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_named_power_output_all_open_report(report, fault=False)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_OUTPUT_OPEN_RULE_ID)
def test_common_named_power_output_open_alias_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-output-open",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_named_power_output_alias_open_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-output-open-control",
        scenario="connector-named-output-open",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-output-open-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_named_power_output_alias_open_report(report, fault=False)

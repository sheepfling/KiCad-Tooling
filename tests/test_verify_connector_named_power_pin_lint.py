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
from tests.verify_peer_power_pin_support import (
    check_ci_with_peer_power_pin_evidence,
    verify_peer_power_pin_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]

NAMED_POWER_INPUT_DIVERGENCE_RULE_ID = "connector.peer_power_input_named_assignment_divergence"
NAMED_POWER_INPUT_OPEN_RULE_ID = "connector.peer_power_input_open_assignment"
NAMED_POWER_INPUT_ALL_OPEN_RULE_ID = "connector.peer_power_input_named_all_open"
NAMED_POWER_OUTPUT_OPEN_RULE_ID = "connector.peer_power_output_open_assignment"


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


def _assert_named_power_input_alias_divergence_report(
    report: DesignLintReport,
    *,
    fault: bool,
) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(
        item for item in report.findings if item.rule_id == NAMED_POWER_INPUT_DIVERGENCE_RULE_ID
    )
    if not fault:
        assert findings == ()
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "PART_ID SYNTHETIC-POWER-INPUT-PEER pin 1 (BIAS_IN): "
        "named connector power-input peer assignments diverge"
    )
    assert finding.evidence["J1.1"] == ("SYNTHETIC_RAIL_A",)
    assert finding.evidence["J2.1"] == ("SYNTHETIC_RAIL_B",)
    assert finding.evidence["distinct_net_assignments"] == (
        "J1.1=SYNTHETIC_RAIL_A",
        "J2.1=SYNTHETIC_RAIL_B",
    )
    assert "do not establish that the nets should be joined" in finding.message


def _assert_named_power_input_alias_open_report(
    report: DesignLintReport,
    *,
    fault: bool,
) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(
        item for item in report.findings if item.rule_id == NAMED_POWER_INPUT_OPEN_RULE_ID
    )
    if not fault:
        assert findings == ()
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "PART_ID SYNTHETIC-POWER-INPUT-PEER pin 1 (BIAS_IN): "
        "named connector power-input peer assignment is open"
    )
    assert finding.evidence["J1.1"] == ("SYNTHETIC_RAIL_A",)
    assert finding.evidence["J2.1"] == ()
    assert finding.evidence["assigned_peer_pins"] == ("J1.1",)
    assert finding.evidence["open_peer_pins"] == ("J2.1",)
    assert "do not establish that the contacts should share a net" in finding.message


def _assert_named_power_input_all_open_report(
    report: DesignLintReport,
    *,
    fault: bool,
) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(
        item for item in report.findings if item.rule_id == NAMED_POWER_INPUT_ALL_OPEN_RULE_ID
    )
    if not fault:
        assert findings == ()
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.subject == (
        "PART_ID SYNTHETIC-POWER-INPUT-PEER pin 1 (BIAS_IN): "
        "named connector power-input peer pin is open everywhere"
    )
    assert finding.evidence["J1.1"] == ()
    assert finding.evidence["J2.1"] == ()
    assert finding.evidence["peer_identity_basis"] == ("part_id",)
    assert finding.evidence["peer_symbols"] == ("Synthetic:PortA", "Synthetic:PortB")
    assert "do not establish that the contacts should share a net" in finding.message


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


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_INPUT_DIVERGENCE_RULE_ID)
def test_named_power_input_alias_divergence_reaches_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-divergence",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_named_power_input_alias_divergence_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-input-divergence-fault",
        scenario="connector-named-divergence",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-input-divergence-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert report.status == "REVIEW"
    _assert_named_power_input_alias_divergence_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_INPUT_DIVERGENCE_RULE_ID)
def test_common_named_power_input_alias_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-divergence",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_named_power_input_alias_divergence_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-input-divergence-control",
        scenario="connector-named-divergence",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-input-divergence-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_named_power_input_alias_divergence_report(report, fault=False)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_INPUT_OPEN_RULE_ID)
def test_named_power_input_open_alias_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-open",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_named_power_input_alias_open_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-input-open-fault",
        scenario="connector-named-open",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-input-open-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert report.status == "REVIEW"
    _assert_named_power_input_alias_open_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_INPUT_OPEN_RULE_ID)
def test_common_named_power_input_open_alias_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-open",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_named_power_input_alias_open_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-input-open-control",
        scenario="connector-named-open",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-input-open-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_named_power_input_alias_open_report(report, fault=False)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_INPUT_ALL_OPEN_RULE_ID)
def test_named_power_input_all_open_alias_reaches_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-input-all-open",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    assert result.design_lint.status == "REVIEW"
    _assert_named_power_input_all_open_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-input-all-open-fault",
        scenario="connector-named-input-all-open",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-input-all-open-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert report.status == "REVIEW"
    _assert_named_power_input_all_open_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=NAMED_POWER_INPUT_ALL_OPEN_RULE_ID)
def test_common_named_power_input_all_open_alias_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_pin_evidence(
        synthetic_project,
        scenario="connector-named-input-all-open",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_named_power_input_all_open_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_pin_evidence(
        synthetic_project,
        "connector-named-power-input-all-open-control",
        scenario="connector-named-input-all-open",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/connector-named-power-input-all-open-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_named_power_input_all_open_report(report, fault=False)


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

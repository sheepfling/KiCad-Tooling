"""Verify component peer power-input findings gate verify and CI."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, ValidationSummary
from tests.verify_peer_power_input_support import (
    check_ci_with_peer_power_input_evidence,
    create_peer_power_input_lint_project,
    verify_peer_power_input_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
]

RULE_ID = "component.peer_power_input_assignment_divergence"
NAMED_OPEN_RULE_ID = "component.peer_power_input_open_assignment"
NAMED_DIVERGENCE_RULE_ID = "component.peer_power_input_named_assignment_divergence"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_peer_power_input_lint_project(tmp_path / "repository")


def _assert_peer_report(
    report: DesignLintReport,
    *,
    fault: bool,
    rule_id: str = RULE_ID,
) -> None:
    findings = [item for item in report.findings if item.rule_id == rule_id]
    coverage = next(item for item in report.component_peer_pin_coverage if item.rule_id == rule_id)
    if not fault:
        assert findings == []
        assert coverage.status == "EVALUATED"
        assert coverage.finding_count == 0
        return

    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert coverage.status == "EVALUATED"
    assert coverage.finding_count == 1
    if rule_id == NAMED_OPEN_RULE_ID:
        assert finding.subject == (
            "Lint:NamedPeerPowerInput pin 1 (BIAS_IN): power-input peer assignment is open"
        )
        assert finding.evidence["U1.1"] == ("SYNTHETIC_RAIL_A",)
        assert finding.evidence["U2.1"] == ()
        assert finding.evidence["open_peer_pins"] == ("U2.1",)
        return

    if rule_id == NAMED_DIVERGENCE_RULE_ID:
        assert finding.subject == (
            "Lint:NamedPeerPowerInput pin 1 (BIAS_IN): named power-input peer assignments differ"
        )
        assert finding.evidence["U1.1"] == ("SYNTHETIC_RAIL_A",)
        assert finding.evidence["U2.1"] == ("SYNTHETIC_RAIL_B",)
        assert "does not establish that the nets must be common" in finding.message
        return

    assert finding.subject == (
        "Lint:GenericPowerInputPeer pin 1: generic peer power-input assignments differ"
    )
    assert finding.evidence["U1.1"] == ("SYNTHETIC_RAIL_A",)
    assert finding.evidence["U2.1"] == ("SYNTHETIC_RAIL_B",)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_split_peer_power_input_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_peer_power_input_evidence(
        synthetic_project,
        scenario="generic-divergence",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_peer_report(result.design_lint, fault=True)

    ci = check_ci_with_peer_power_input_evidence(
        synthetic_project,
        "component-peer-power-input-fault",
        scenario="generic-divergence",
        fault=True,
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/component-peer-power-input-fault/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/component-peer-power-input-fault/controller/design-lint.json",
        DesignLintReport,
    )
    _assert_peer_report(report, fault=True)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_peer_power_input_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_input_evidence(
        synthetic_project,
        scenario="generic-divergence",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_peer_report(result.design_lint, fault=False)

    ci = check_ci_with_peer_power_input_evidence(
        synthetic_project,
        "component-peer-power-input-control",
        scenario="generic-divergence",
        fault=False,
    )
    assert ci.status == "FAIL"
    summary = read_model(
        synthetic_project / "build/component-peer-power-input-control/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        synthetic_project / "build/component-peer-power-input-control/controller/design-lint.json",
        DesignLintReport,
    )
    _assert_peer_report(report, fault=False)


@pytest.mark.design_lint_rule(rule_id=NAMED_OPEN_RULE_ID)
def test_open_named_peer_power_input_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_peer_power_input_evidence(
        synthetic_project,
        scenario="named-open",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_peer_report(result.design_lint, fault=True, rule_id=NAMED_OPEN_RULE_ID)

    ci = check_ci_with_peer_power_input_evidence(
        synthetic_project,
        "component-peer-named-power-input-open-fault",
        scenario="named-open",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/component-peer-named-power-input-open-fault/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_peer_report(report, fault=True, rule_id=NAMED_OPEN_RULE_ID)


@pytest.mark.design_lint_rule(rule_id=NAMED_OPEN_RULE_ID)
def test_assigned_named_peer_power_input_control_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_input_evidence(
        synthetic_project,
        scenario="named-open",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_peer_report(result.design_lint, fault=False, rule_id=NAMED_OPEN_RULE_ID)

    ci = check_ci_with_peer_power_input_evidence(
        synthetic_project,
        "component-peer-named-power-input-open-control",
        scenario="named-open",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = synthetic_project / "build/component-peer-named-power-input-open-control/controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_peer_report(report, fault=False, rule_id=NAMED_OPEN_RULE_ID)


@pytest.mark.design_lint_rule(rule_id=NAMED_DIVERGENCE_RULE_ID)
def test_split_named_peer_power_input_reaches_verify_and_ci(synthetic_project: Path) -> None:
    result = verify_peer_power_input_evidence(
        synthetic_project,
        scenario="named-divergence",
        fault=True,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_peer_report(result.design_lint, fault=True, rule_id=NAMED_DIVERGENCE_RULE_ID)

    ci = check_ci_with_peer_power_input_evidence(
        synthetic_project,
        "component-peer-named-power-input-divergence-fault",
        scenario="named-divergence",
        fault=True,
    )
    assert ci.status == "FAIL"
    output = (
        synthetic_project / "build/component-peer-named-power-input-divergence-fault/controller"
    )
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_peer_report(report, fault=True, rule_id=NAMED_DIVERGENCE_RULE_ID)


@pytest.mark.design_lint_rule(rule_id=NAMED_DIVERGENCE_RULE_ID)
def test_common_named_peer_power_input_stays_quiet_in_verify_and_ci(
    synthetic_project: Path,
) -> None:
    result = verify_peer_power_input_evidence(
        synthetic_project,
        scenario="named-divergence",
        fault=False,
    )

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_peer_report(result.design_lint, fault=False, rule_id=NAMED_DIVERGENCE_RULE_ID)

    ci = check_ci_with_peer_power_input_evidence(
        synthetic_project,
        "component-peer-named-power-input-divergence-control",
        scenario="named-divergence",
        fault=False,
    )
    assert ci.status == "FAIL"
    output = (
        synthetic_project / "build/component-peer-named-power-input-divergence-control/controller"
    )
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_peer_report(report, fault=False, rule_id=NAMED_DIVERGENCE_RULE_ID)

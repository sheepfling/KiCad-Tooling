"""Carry an open named component supply pin through project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, ValidationSummary
from tests.design_lint_fixtures.named_component_power_pins import (
    named_component_supply_pin_cases,
)
from tests.verify_component_power_pin_gate_support import (
    check_all_component_power_pin_evidence,
    create_component_power_pin_lint_project,
    verify_component_power_pin_evidence,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
]

RULE_ID = "component.unconnected_supply_pin"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_power_pin_lint_project(tmp_path / "repository")


def _assert_open_component_supply(report: DesignLintReport) -> None:
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == "U1.1: VDD"
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["U1.1"] == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_named_component_supply_pin_reaches_verify_and_check_all(
    synthetic_project: Path,
) -> None:
    observed = named_component_supply_pin_cases()["unconnected-named-component-supply-fault"]
    result = verify_component_power_pin_evidence(synthetic_project, observed)

    assert result.status == "FAIL", result.error
    assert result.design_lint is not None
    _assert_open_component_supply(result.design_lint)

    output_name = "named-component-supply-fault"
    ci = check_all_component_power_pin_evidence(synthetic_project, output_name, observed)
    assert ci.status == "FAIL"
    output = synthetic_project / "build" / output_name / "controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    _assert_open_component_supply(report)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_assigned_named_component_supply_pin_is_a_gate_control(
    synthetic_project: Path,
) -> None:
    observed = named_component_supply_pin_cases()["unconnected-named-component-power-control"]
    result = verify_component_power_pin_evidence(synthetic_project, observed)

    assert result.design_lint is not None
    assert not any(item.rule_id == RULE_ID for item in result.design_lint.findings)

    output_name = "named-component-supply-control"
    ci = check_all_component_power_pin_evidence(synthetic_project, output_name, observed)
    assert ci.status == "FAIL"
    output = synthetic_project / "build" / output_name / "controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(output / "design-lint.json", DesignLintReport)
    assert not any(item.rule_id == RULE_ID for item in report.findings)

"""Carry both named power-pin role conflicts through project gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import DesignLintReport, NetlistContract, ValidationSummary
from tests.design_lint_fixtures.power_pin_net_roles import (
    positive_supply_on_return_netlist,
    return_pin_on_positive_rail_netlist,
    supply_pin_on_rail_netlist,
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

RULE_ID = "power.pin_function_net_role_conflict"


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_power_pin_lint_project(tmp_path / "repository")


def _assert_role_review(report: DesignLintReport, *, subject: str, pin: str, net: str) -> None:
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == subject
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence[pin][0].startswith("native_function=")
    assert finding.evidence["assigned_net"] == (net,)


def _run_gate_pair(
    root: Path,
    *,
    output_name: str,
    observed: NetlistContract,
    expected_subject: str | None = None,
    pin: str = "U1.1",
    net: str = "GND",
) -> None:
    result = verify_component_power_pin_evidence(root, observed)
    assert result.design_lint is not None
    if expected_subject is None:
        assert not any(item.rule_id == RULE_ID for item in result.design_lint.findings)
    else:
        _assert_role_review(result.design_lint, subject=expected_subject, pin=pin, net=net)

    check_all_component_power_pin_evidence(root, output_name, observed)
    output = root / "build" / output_name / "controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert "design_lint" in summary.checks
    report = read_model(output / "design-lint.json", DesignLintReport)
    if expected_subject is None:
        assert not any(item.rule_id == RULE_ID for item in report.findings)
    else:
        _assert_role_review(report, subject=expected_subject, pin=pin, net=net)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_positive_supply_pin_on_return_net_reaches_verify_and_check_all(
    synthetic_project: Path,
) -> None:
    _run_gate_pair(
        synthetic_project,
        output_name="named-positive-supply-on-return-fault",
        observed=positive_supply_on_return_netlist(),
        expected_subject="U1.1: VDD pin assigned to GND",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_return_pin_on_positive_rail_reaches_verify_and_check_all(
    synthetic_project: Path,
) -> None:
    _run_gate_pair(
        synthetic_project,
        output_name="named-return-on-positive-rail-fault",
        observed=return_pin_on_positive_rail_netlist(),
        expected_subject="U1.2: GND pin assigned to +3V3",
        pin="U1.2",
        net="+3V3",
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_positive_supply_and_return_assignments_are_gate_controls(
    synthetic_project: Path,
) -> None:
    _run_gate_pair(
        synthetic_project,
        output_name="named-power-pin-role-control",
        observed=supply_pin_on_rail_netlist("+3V3"),
    )

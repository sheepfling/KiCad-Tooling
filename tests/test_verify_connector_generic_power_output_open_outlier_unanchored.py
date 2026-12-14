"""Carry unanchored generic connector power-output review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from tests.verify_design_lint_support import connector_lint_policy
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

RULE_ID = "connector.generic_peer_power_output_open_outlier_unanchored"
SCENARIO = "connector-generic-output-open-outlier-unanchored"
PolicyMode = Literal["review", "block", "off"]
PolicyDecision = Literal["default_off", "block", "off", "ignore"]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_peer_power_pin_lint_project(tmp_path / "repository")


def _write_policy(
    project: Path,
    *,
    mode: PolicyMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = connector_lint_policy(ignores=ignores)
    rules = policy.rules
    if mode is not None:
        rules = (
            *rules,
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason=f"Synthetic project gate policy selects {mode}.",
            ),
        )
    write_model(
        contract_path,
        contract.model_copy(update={"design_lint": policy.model_copy(update={"rules": rules})}),
    )


def _run_gate(
    project: Path,
    *,
    gate: str,
    fault: bool,
    output_name: str,
) -> DesignLintReport:
    if gate == "verify":
        result = verify_peer_power_pin_evidence(project, scenario=SCENARIO, fault=fault)
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        return result.design_lint

    result = check_ci_with_peer_power_pin_evidence(
        project, output_name, scenario=SCENARIO, fault=fault
    )
    assert result.status == "FAIL"
    output = project / "build" / output_name / "controller"
    summary = read_model(output / "summary.json", ValidationSummary)
    assert summary.checks["design_lint"].status == "FAIL"
    return read_model(output / "design-lint.json", DesignLintReport)


def _assert_coverage_is_still_undeclared(report: DesignLintReport) -> None:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"


def _finding(report: DesignLintReport) -> DesignLintFinding:
    _assert_coverage_is_still_undeclared(report)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["peer_identity"] == ("SYNTHETIC-GENERIC-POWER-OUTPUT-001",)
    assert finding.evidence["assigned_net"] == ("VBUS",)
    assert finding.evidence["assigned_peer_pins"] == ("J1.2", "J2.2", "J3.2")
    assert finding.evidence["open_peer_pins"] == ("J4.2",)
    assert finding.evidence["shared_anchor_contacts"] == ()
    return finding


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("fault", "scenario_id"),
    (pytest.param(True, "fault", id="fault"), pytest.param(False, "control", id="valid-control")),
)
def test_unanchored_peer_open_is_visible_through_project_gates(
    synthetic_project: Path,
    gate: str,
    fault: bool,
    scenario_id: str,
) -> None:
    _write_policy(synthetic_project, mode="review")
    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=fault,
        output_name=f"generic-power-output-{gate}-{scenario_id}",
    )
    _assert_coverage_is_still_undeclared(report)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    if not fault:
        assert findings == ()
        return

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("default_off", None, "RULE_OFF", id="catalog-default-off"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_unanchored_peer_open_at_both_gates(
    synthetic_project: Path,
    gate: str,
    decision: PolicyDecision,
    mode: PolicyMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        _write_policy(synthetic_project, mode="review")
        initial = _run_gate(
            synthetic_project,
            gate="verify",
            fault=True,
            output_name="generic-power-output-ignore-baseline",
        )
        initial_finding = _finding(initial)
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=initial_finding.fingerprint,
                reason="Synthetic project reviewed this exact open peer contact.",
            ),
        )
    _write_policy(synthetic_project, mode=mode, ignores=ignores)

    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=True,
        output_name=f"generic-power-output-policy-{decision}-{gate}",
    )
    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition

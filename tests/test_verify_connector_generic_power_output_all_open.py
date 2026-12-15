"""Carry anchored generic power-output peer review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintReport
from tests.verify_peer_power_pin_gate_support import (
    PeerPowerGate,
    PeerPowerRuleMode,
    assert_peer_power_pin_coverage_undeclared,
    run_peer_power_pin_project_gate,
    write_peer_power_pin_policy,
)
from tests.verify_peer_power_pin_support import create_peer_power_pin_lint_project

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]

RULE_ID = "connector.generic_peer_power_output_all_open"
SCENARIO = "connector-generic-output-all-open"
PolicyDecision = Literal["default_off", "block", "off", "ignore"]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_peer_power_pin_lint_project(tmp_path / "repository")


def _finding(report: DesignLintReport) -> DesignLintFinding:
    assert_peer_power_pin_coverage_undeclared(report)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["peer_identity"] == ("SYNTHETIC-GENERIC-POWER-OUTPUT-001",)
    assert finding.evidence["J1.2"] == ()
    assert finding.evidence["J4.2"] == ()
    assert finding.evidence["pin_electrical_type"] == ("power_out",)
    assert finding.evidence["shared_anchor_contacts"] == ("J1.1 / J2.1 / J3.1 / J4.1 -> +5V",)
    return finding


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_anchored_generic_power_output_open_is_visible_when_project_opts_in(
    synthetic_project: Path,
    gate: PeerPowerGate,
) -> None:
    write_peer_power_pin_policy(synthetic_project, rule_id=RULE_ID, mode="review")
    report = run_peer_power_pin_project_gate(
        synthetic_project,
        gate=gate,
        scenario=SCENARIO,
        fault=True,
        output_name=f"generic-power-output-{gate}-fault",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_all_assigned_generic_power_output_peer_control_is_quiet(
    synthetic_project: Path,
    gate: PeerPowerGate,
) -> None:
    write_peer_power_pin_policy(synthetic_project, rule_id=RULE_ID, mode="review")
    report = run_peer_power_pin_project_gate(
        synthetic_project,
        gate=gate,
        scenario=SCENARIO,
        fault=False,
        output_name=f"generic-power-output-{gate}-valid-control",
    )

    assert_peer_power_pin_coverage_undeclared(report)
    assert tuple(item for item in report.findings if item.rule_id == RULE_ID) == ()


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
def test_project_policy_controls_anchored_generic_power_output_at_both_gates(
    synthetic_project: Path,
    gate: PeerPowerGate,
    decision: PolicyDecision,
    mode: PeerPowerRuleMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        write_peer_power_pin_policy(synthetic_project, rule_id=RULE_ID, mode="review")
        baseline = run_peer_power_pin_project_gate(
            synthetic_project,
            gate="verify",
            scenario=SCENARIO,
            fault=True,
            output_name="generic-power-output-ignore-baseline",
        )
        initial_finding = _finding(baseline)
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=initial_finding.fingerprint,
                reason="Synthetic project reviewed this exact anchored all-open output peer group.",
            ),
        )

    write_peer_power_pin_policy(synthetic_project, rule_id=RULE_ID, mode=mode, ignores=ignores)
    report = run_peer_power_pin_project_gate(
        synthetic_project,
        gate=gate,
        scenario=SCENARIO,
        fault=True,
        output_name=f"generic-power-output-policy-{decision}-{gate}",
    )
    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition

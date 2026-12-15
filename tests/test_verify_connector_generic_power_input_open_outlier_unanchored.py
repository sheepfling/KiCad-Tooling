"""Carry partial generic power-input peer review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintReport
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_partial_open_part_id_peer_netlist,
)
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
    run_connector_peer_lint_gate,
    set_connector_peer_rule_policy,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]

RULE_ID = "connector.generic_peer_power_input_open_outlier_unanchored"
PolicyDecision = Literal["default_off", "block", "off", "ignore"]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_connector_peer_lint_project(tmp_path / "repository")


def _netlist(*, partial_open: bool) -> bytes:
    assigned_references = ("J1", "J2", "J3") if partial_open else ("J1", "J2", "J3", "J4")
    observed = generic_partial_open_part_id_peer_netlist(
        assigned_references=assigned_references,
        anchor_nets=(),
    )
    return peer_pin_netlist_xml(observed).encode("utf-8")


def _report(
    project: Path,
    *,
    gate: ProjectGate,
    partial_open: bool,
    output_name: str,
) -> DesignLintReport:
    return run_connector_peer_lint_gate(
        project,
        gate=gate,
        netlist=_netlist(partial_open=partial_open),
        output_name=output_name,
    )


def _finding(report: DesignLintReport) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["pin_number"] == ("2",)
    assert finding.evidence["assigned_net"] == ("VBUS",)
    assert finding.evidence["assigned_peer_pins"] == ("J1.2", "J2.2", "J3.2")
    assert finding.evidence["open_peer_pins"] == ("J4.2",)
    assert finding.evidence["shared_anchor_contacts"] == ()
    return finding


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_partial_open_peer_warning_reaches_verify_and_check_all(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project explicitly reviews partial generic power-input peers",
    )

    report = _report(
        synthetic_project,
        gate=gate,
        partial_open=True,
        output_name=f"generic-power-input-partial-open-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_fully_assigned_peer_control_is_quiet_through_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project explicitly reviews partial generic power-input peers",
    )

    report = _report(
        synthetic_project,
        gate=gate,
        partial_open=False,
        output_name=f"generic-power-input-common-assignment-{gate}",
    )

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
def test_project_policy_controls_partial_open_peer_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        set_connector_peer_rule_policy(
            synthetic_project,
            rule_id=RULE_ID,
            mode="review",
            reason="Synthetic project explicitly reviews partial generic power-input peers",
        )
        baseline = _report(
            synthetic_project,
            gate="verify",
            partial_open=True,
            output_name="generic-power-input-ignore-baseline",
        )
        baseline_finding = _finding(baseline)
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=baseline_finding.fingerprint,
                reason="Synthetic project reviewed this exact partial-open peer pattern",
            ),
        )

    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project gate policy selects {decision}",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        partial_open=True,
        output_name=f"generic-power-input-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition

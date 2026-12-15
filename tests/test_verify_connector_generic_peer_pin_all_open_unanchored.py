"""Carry unanchored generic peer-pin review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintReport
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_peer_pin_all_open import generic_open_peer_netlist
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
]

RULE_ID = "connector.generic_peer_pin_all_open_unanchored"
PolicyDecision = Literal["default_off", "review", "block", "off", "ignore"]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_connector_peer_lint_project(tmp_path / "repository")


def _netlist(*, assigned_target: bool = False) -> bytes:
    source = generic_open_peer_netlist(
        open_pin_assignments=not assigned_target,
        anchor_nets=("PORT_A", "PORT_B", "PORT_C"),
    )
    return peer_pin_netlist_xml(source).encode("utf-8")


def _report(
    project: Path,
    *,
    gate: ProjectGate,
    assigned_target: bool = False,
    output_name: str,
) -> DesignLintReport:
    return run_connector_peer_lint_gate(
        project,
        gate=gate,
        netlist=_netlist(assigned_target=assigned_target),
        output_name=output_name,
    )


def _finding(report: DesignLintReport) -> DesignLintFinding:
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == (
        "Lint:PassiveGenericPort pin 2: generic peer contact is open everywhere without a shared anchor"
    )
    assert all(finding.evidence[f"J{index}.2"] == () for index in range(1, 4))
    assert finding.evidence["peer_assignment_context"] == (
        "1: J1.1 -> PORT_A; J2.1 -> PORT_B; J3.1 -> PORT_C",
    )
    return finding


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_catalog_default_keeps_unanchored_generic_peer_opt_in(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        output_name=f"generic-peer-unanchored-default-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_review_exposes_unanchored_generic_peer(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project explicitly reviews unanchored connector peers.",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        output_name=f"generic-peer-unanchored-review-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_assigned_target_is_a_valid_project_gate_control(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project explicitly reviews unanchored connector peers.",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        assigned_target=True,
        output_name=f"generic-peer-unanchored-control-{gate}",
    )

    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert tuple(item for item in report.findings if item.rule_id == RULE_ID) == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("default_off", None, "RULE_OFF", id="catalog-default-off"),
        pytest.param("review", "review", "OPEN", id="project-review"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_unanchored_generic_peer_at_both_gates(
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
            reason="Synthetic project reviews unanchored connector peers.",
        )
        baseline = _report(
            synthetic_project,
            gate="verify",
            output_name="generic-peer-unanchored-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact all-open peer contact.",
            ),
        )

    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project selects {decision} for unanchored peer review.",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        output_name=f"generic-peer-unanchored-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition

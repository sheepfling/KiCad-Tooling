"""Carry generic mixed-open component peer review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintReport,
    NetlistContract,
)
from tests.component_peer_pin_support import component_peer_coverage
from tests.design_lint_fixtures.component_peer_pin_all_open import (
    generic_component_peer_mixed_netlist,
)
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "component.generic_peer_pin_mixed_open"
PolicyDecision = Literal["default_off", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_peer_lint_project(tmp_path / "repository")


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
    reason: str,
) -> None:
    set_component_peer_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=reason,
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    return run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=output_name,
    )


def _finding(report: DesignLintReport):
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["assigned_pins"] == ("U1.2", "U2.2")
    assert finding.evidence["unassigned_pins"] == ("U3.2",)
    assert finding.evidence["shared_assignment_net"] == ("LOAD",)
    assert finding.evidence["shared_anchor_contacts"] == ("U1.1 / U2.1 / U3.1 -> SHARED",)
    coverage = component_peer_coverage(report, RULE_ID)
    assert coverage.status == "EVALUATED"
    assert coverage.netlist_sha256 == report.netlist_sha256
    assert coverage.candidate_group_count == coverage.finding_count == 1
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_catalog_default_keeps_mixed_open_component_peer_review_opt_in(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=generic_component_peer_mixed_netlist(),
        output_name=f"component-peer-mixed-open-default-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == ("off", "RULE_OFF")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_review_exposes_mixed_open_generic_component_peer(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into mixed-open component-peer review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=generic_component_peer_mixed_netlist(),
        output_name=f"component-peer-mixed-open-review-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "observed",
    (
        generic_component_peer_mixed_netlist(target_nets=("LOAD", "LOAD", "LOAD")),
        generic_component_peer_mixed_netlist(target_nets=("LOAD_A", "LOAD_B", None)),
        generic_component_peer_mixed_netlist(target_nets=("LOAD", None, None)),
        generic_component_peer_mixed_netlist(anchor_nets=(None, None, None)),
    ),
    ids=("all-connected", "assigned-peers-disagree", "one-assigned-peer", "no-anchor"),
)
def test_mixed_open_component_peer_boundaries_are_valid_project_gate_controls(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into mixed-open component-peer review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"component-peer-mixed-open-control-{gate}",
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)
    coverage = component_peer_coverage(report, RULE_ID)
    assert coverage.status == "EVALUATED"
    assert coverage.candidate_group_count == coverage.finding_count == 0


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
def test_project_policy_controls_mixed_open_component_peer_review(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        _set_rule_policy(
            synthetic_project,
            mode="review",
            reason="Synthetic project opts into mixed-open component-peer review.",
        )
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=generic_component_peer_mixed_netlist(),
            output_name="component-peer-mixed-open-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact partially open peer group.",
            ),
        )

    _set_rule_policy(
        synthetic_project,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project gate policy selects {decision}.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=generic_component_peer_mixed_netlist(),
        output_name=f"component-peer-mixed-open-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition

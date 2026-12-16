"""Carry generic component peer assignment outlier review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintReport,
    NetlistContract,
)
from tests.component_peer_pin_support import component_peer_coverage, peer_component_pin_netlist
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "component.generic_peer_pin_assignment_outlier"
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


def _assignment_netlist(
    assignments: tuple[str, ...] = ("PEER_DATA", "PEER_DATA", "OTHER_DATA"),
    *,
    shared_anchor: bool = True,
    pin_function: str = "Pin_2",
    electrical_type: str = "passive",
) -> NetlistContract:
    references = tuple(f"U{index}" for index in range(1, len(assignments) + 1))
    observed = peer_component_pin_netlist(
        references=references,
        pin_nets=assignments,
        default_symbol="Synthetic:PeerModule",
        pin_electrical_types=(electrical_type,) * len(references),
        pin_function=pin_function,
    )
    if shared_anchor:
        return observed
    return observed.model_copy(
        update={"nets": {name: pins for name, pins in observed.nets.items() if name != "DATA"}}
    )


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
    assert finding.evidence["majority_net"] == ("PEER_DATA",)
    assert finding.evidence["outlier_pins"] == ("U3.2",)
    assert finding.evidence["U1.2"] == ("PEER_DATA",)
    assert finding.evidence["U2.2"] == ("PEER_DATA",)
    assert finding.evidence["U3.2"] == ("OTHER_DATA",)
    assert finding.evidence["shared_anchor_contacts"] == ("U1.1 / U2.1 / U3.1 -> DATA",)
    coverage = component_peer_coverage(report, RULE_ID)
    assert coverage.status == "EVALUATED"
    assert coverage.netlist_sha256 == report.netlist_sha256
    assert coverage.candidate_group_count == coverage.finding_count == 1
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_catalog_default_keeps_generic_component_assignment_outlier_opt_in(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=_assignment_netlist(),
        output_name=f"component-peer-assignment-outlier-default-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == ("off", "RULE_OFF")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_review_exposes_generic_component_peer_assignment_outlier(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into generic component peer assignment review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=_assignment_netlist(),
        output_name=f"component-peer-assignment-outlier-review-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("observed", "expected_coverage_status"),
    (
        (_assignment_netlist(("DATA_A", "DATA_A", "DATA_A")), "EVALUATED"),
        (_assignment_netlist(("DATA_A", "DATA_A", "DATA_B", "DATA_B")), "EVALUATED"),
        (_assignment_netlist(("DATA_A", "DATA_A", "DATA_B", "DATA_C")), "EVALUATED"),
        (_assignment_netlist(("DATA_A", "DATA_B")), "EVALUATED"),
        (_assignment_netlist(shared_anchor=False), "EVALUATED"),
        (_assignment_netlist(pin_function="DATA"), "NO_COMPATIBLE_PIN_FUNCTIONS"),
        (_assignment_netlist(electrical_type="input"), "NO_COMPATIBLE_PIN_FUNCTIONS"),
    ),
    ids=(
        "all-same",
        "tie-at-half",
        "no-unique-majority",
        "two-peers",
        "no-anchor",
        "named-function",
        "directional-type",
    ),
)
def test_generic_component_assignment_outlier_controls_are_quiet_at_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
    expected_coverage_status: Literal["EVALUATED", "NO_COMPATIBLE_PIN_FUNCTIONS"],
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into generic component peer assignment review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"component-peer-assignment-outlier-control-{gate}",
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)
    coverage = component_peer_coverage(report, RULE_ID)
    assert coverage.status == expected_coverage_status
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
def test_project_policy_controls_generic_component_assignment_outlier(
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
            reason="Synthetic project opts into generic component peer assignment review.",
        )
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=_assignment_netlist(),
            output_name="component-peer-assignment-outlier-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact peer assignment exception.",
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
        observed=_assignment_netlist(),
        output_name=f"component-peer-assignment-outlier-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"

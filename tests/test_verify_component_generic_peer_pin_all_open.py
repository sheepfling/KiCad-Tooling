"""Carry generic all-open component-peer review through project gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    DesignLintRuleOverride,
    NetlistContract,
    ProjectTestContract,
    ValidationSummary,
)
from tests.component_peer_pin_support import component_peer_coverage
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.component_peer_pin_all_open import generic_component_peer_netlist
from tests.verify_component_power_pin_gate_support import (
    check_all_component_power_pin_evidence,
    create_component_power_pin_lint_project,
    verify_component_power_pin_evidence,
)

RULE_ID = "component.generic_peer_pin_all_open"
PolicyDecision = Literal["default_off", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_power_pin_lint_project(tmp_path / "repository")


def _set_rule_policy(
    project: Path,
    *,
    mode: Literal["review", "block", "off"] | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
    reason: str,
) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    rules = tuple(rule for rule in policy.rules if rule.rule_id != RULE_ID)
    retained_ignores = tuple(item for item in policy.ignores if item.rule_id != RULE_ID)
    if mode is not None:
        rules = (
            *rules,
            DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason=reason),
        )
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": policy.model_copy(
                    update={"rules": rules, "ignores": (*retained_ignores, *ignores)}
                )
            },
        ),
    )


def _run_gate(
    project: Path,
    *,
    gate: Literal["verify", "check_all"],
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    if gate == "verify":
        result = verify_component_power_pin_evidence(project, observed)
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        report = result.design_lint
    else:
        summary = check_all_component_power_pin_evidence(project, output_name, observed)
        assert summary.status == "FAIL"
        output = project / "build" / output_name / "controller"
        persisted_summary = read_model(output / "summary.json", ValidationSummary)
        assert persisted_summary.checks["design_lint"].status == "FAIL"
        report = read_model(output / "design-lint.json", DesignLintReport)

    expected_netlist_digest = hashlib.sha256(
        peer_pin_netlist_xml(observed).encode("utf-8")
    ).hexdigest()
    assert report.netlist_sha256 == expected_netlist_digest
    return report


def _finding(report: DesignLintReport):
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["unassigned_pins"] == ("U1.2", "U2.2")
    assert finding.evidence["shared_anchor_contacts"] == ("U1.1 / U2.1 -> SHARED",)
    coverage = component_peer_coverage(report, RULE_ID)
    assert coverage.status == "EVALUATED"
    assert coverage.netlist_sha256 == report.netlist_sha256
    assert coverage.candidate_group_count == coverage.finding_count == 1
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_catalog_default_keeps_generic_component_peer_review_opt_in(
    synthetic_project: Path,
    gate: Literal["verify", "check_all"],
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=generic_component_peer_netlist(),
        output_name=f"component-peer-all-open-default-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == ("off", "RULE_OFF")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_review_exposes_generic_all_open_component_peer(
    synthetic_project: Path,
    gate: Literal["verify", "check_all"],
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into generic component-peer review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=generic_component_peer_netlist(),
        output_name=f"component-peer-all-open-review-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "target_nets",
    (("LOAD", "LOAD"), ("LOAD_A", "LOAD_B")),
    ids=("common-assignment", "separate-assignments"),
)
def test_assigned_component_peer_pins_are_valid_project_gate_controls(
    synthetic_project: Path,
    gate: Literal["verify", "check_all"],
    target_nets: tuple[str, str],
) -> None:
    _set_rule_policy(
        synthetic_project,
        mode="review",
        reason="Synthetic project opts into generic component-peer review.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=generic_component_peer_netlist(target_nets=target_nets),
        output_name=f"component-peer-all-open-control-{gate}-{target_nets[0]}",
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
def test_project_policy_controls_generic_component_peer_review(
    synthetic_project: Path,
    gate: Literal["verify", "check_all"],
    decision: PolicyDecision,
    mode: Literal["review", "block", "off"] | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        _set_rule_policy(
            synthetic_project,
            mode="review",
            reason="Synthetic project opts into generic component-peer review.",
        )
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=generic_component_peer_netlist(),
            output_name="component-peer-all-open-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact open generic peer pin.",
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
        observed=generic_component_peer_netlist(),
        output_name=f"component-peer-all-open-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition

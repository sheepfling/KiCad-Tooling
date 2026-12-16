"""Carry authored regulator-feedback findings through project verification gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding, DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.project_models import ProjectTestContract
from kicad_tooling.hwrepo.regulator_feedback_models import RegulatorFeedbackMap
from tests.test_regulator_feedback import regulator_feedback_map, regulator_netlist
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "power.regulator_feedback_mismatch"
PolicyDecision = Literal["review", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.rule_gate_integrity,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    project = create_component_peer_lint_project(tmp_path / "repository")
    _set_feedback_map(project, regulator_feedback_map())
    return project


def _contract_path(project: Path) -> Path:
    return project / "examples/projects/controller/tests/contract.json"


def _set_feedback_map(
    project: Path,
    feedback_map: RegulatorFeedbackMap | None,
) -> None:
    contract_path = _contract_path(project)
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": policy.model_copy(update={"regulator_feedback_map": feedback_map})
            }
        ),
    )


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    set_component_peer_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason="Synthetic project records a regulator-feedback disposition.",
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=output_name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    contract_path = _contract_path(project)
    assert report.policy_path == contract_path.relative_to(project).as_posix()
    assert report.policy_sha256 == hashlib.sha256(contract_path.read_bytes()).hexdigest()
    assert report.netlist_sha256
    if report.regulator_feedback_coverage.status != "NOT_REQUESTED":
        assert report.regulator_feedback_coverage.netlist_sha256 == report.netlist_sha256
    return report


def _finding(report: DesignLintReport) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == "U1: mapped feedback divider"
    assert finding.evidence["profile"] == ("main-rail",)
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_feedback_value_fault_reaches_source_bound_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    requirements = regulator_feedback_map()
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=regulator_netlist(fault="upper-resistor-outside-range"),
        output_name=f"regulator-feedback-value-fault-{gate}",
    )

    finding = _finding(report)
    entry = report.regulator_feedback_coverage.entries[0]
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.evidence["basis"] == (requirements.regulators[0].basis,)
    assert finding.evidence["nominal_resistance_ohms"] == ("R1=220000 Ω", "R2=33000 Ω")
    assert entry.status == "OUT_OF_RANGE"
    assert (entry.calculated_output_minimum_v or 0) > entry.target_output_maximum_v


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("review", "review", "OPEN", id="project-review"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_regulator_feedback_finding(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    observed = regulator_netlist(fault="upper-resistor-outside-range")
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=observed,
            output_name="regulator-feedback-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviews this exact feedback-divider exception.",
            ),
        )

    _set_rule_policy(
        synthetic_project,
        mode=None if decision == "ignore" else mode,
        ignores=ignores,
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"regulator-feedback-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == mode
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(regulator_netlist(), id="exact-divider"),
        pytest.param(regulator_netlist(with_compensation_capacitor=True), id="compensation-cap"),
    ),
)
def test_valid_feedback_topologies_remain_quiet(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"regulator-feedback-control-{gate}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}
    coverage = report.regulator_feedback_coverage
    assert coverage.status == "COMPLETE"
    assert coverage.entries[0].status == "COMPLETE"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("fault", "expected_issue"),
    (
        pytest.param("wrong-output-net", "U1.1", id="wrong-output-pin-net"),
        pytest.param("split-feedback-node", "FB2", id="split-feedback-node"),
        pytest.param("wrong-reference-net", "R2.2", id="wrong-divider-reference"),
        pytest.param("dnp-lower-resistor", "R2", id="dnp-lower-resistor"),
        pytest.param(
            "unmapped-feedback-resistor", "unmapped fitted resistors", id="extra-resistor"
        ),
    ),
)
def test_feedback_mapping_faults_remain_reviewable_through_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    fault: str,
    expected_issue: str,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=regulator_netlist(fault=fault),
        output_name=f"regulator-feedback-map-fault-{fault}-{gate}",
    )

    finding = _finding(report)
    entry = report.regulator_feedback_coverage.entries[0]
    assert report.status == "REVIEW"
    assert entry.status == "INCOMPLETE"
    assert any(expected_issue.casefold() in issue.casefold() for issue in entry.issues)
    assert finding.evidence["issues"] == entry.issues


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_unconfigured_feedback_map_does_not_infer_from_regulator_values(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_feedback_map(synthetic_project, None)
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=regulator_netlist(fault="upper-resistor-outside-range"),
        output_name=f"regulator-feedback-no-map-{gate}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}
    assert report.regulator_feedback_coverage.status == "NOT_REQUESTED"
    assert report.regulator_feedback_coverage.entries == ()

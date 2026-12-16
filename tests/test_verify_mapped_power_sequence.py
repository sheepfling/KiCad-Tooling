"""Carry authored power-sequence mismatches through project verification gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    NetlistContract,
    ProjectTestContract,
)
from kicad_tooling.hwrepo.power_sequence_models import (
    PowerSequenceMap,
    power_sequence_map_sha256,
)
from tests.power_sequence_support import (
    RULE_ID,
    power_sequence_map,
    power_sequence_netlist,
)
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

PolicyDecision = Literal["review", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    project = create_component_peer_lint_project(tmp_path / "repository")
    _set_power_sequence_map(project, power_sequence_map())
    return project


def _set_power_sequence_map(
    project: Path,
    sequence_map: PowerSequenceMap | None,
) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"power_sequence_map": sequence_map})}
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
        reason="Synthetic project records a mapped power-sequence disposition.",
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
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )


def _finding(report: DesignLintReport) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    return findings[0]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_mapped_sequence_mismatch_reaches_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    sequence_map = power_sequence_map()
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=power_sequence_netlist(fault="open-enable"),
        output_name=f"mapped-power-sequence-fault-{gate}",
    )

    finding = _finding(report)
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert any("U2.1 is assigned to FLOATING" in issue for issue in finding.evidence["issues"])
    assert finding.evidence["map_sha256"] == (power_sequence_map_sha256(sequence_map),)
    assert finding.evidence["sequence_map_basis"] == (sequence_map.basis,)
    assert run.status == "EVALUATED"
    assert run.requirement_count == len(sequence_map.stages) + len(sequence_map.dependencies)
    assert run.finding_count == 1
    assert run.map_sha256 == power_sequence_map_sha256(sequence_map)
    assert run.netlist_sha256 == report.netlist_sha256


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_satisfied_sequence_map_remains_quiet(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=power_sequence_netlist(),
        output_name=f"mapped-power-sequence-control-{gate}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert (run.status, run.finding_count) == ("EVALUATED", 0)
    assert run.map_sha256 == power_sequence_map_sha256(power_sequence_map())
    assert run.netlist_sha256 == report.netlist_sha256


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
def test_project_policy_controls_mapped_sequence_finding(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=power_sequence_netlist(fault="open-enable"),
            output_name="mapped-power-sequence-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project accepts this exact reviewed sequence exception.",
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
        observed=power_sequence_netlist(fault="open-enable"),
        output_name=f"mapped-power-sequence-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == mode
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_unconfigured_sequence_check_does_not_infer_requirements(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_power_sequence_map(synthetic_project, None)
    named_pins = power_sequence_netlist().model_copy(
        update={"pin_functions": {"U1.3": "PG", "U2.1": "EN"}}
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=named_pins,
        output_name=f"unconfigured-power-sequence-{gate}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert run.status == "NOT_CONFIGURED"
    assert run.requirement_count == 0
    assert run.finding_count == 0

"""Carry project-authored IC decoupling minima through native-depth gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingMap
from kicad_tooling.hwrepo.models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintReport,
    NetlistContract,
    ProjectTestContract,
)
from tests.design_lint_fixtures.ic_decoupling import (
    ic_decoupling_map,
    ic_decoupling_netlist,
)
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "power.ic_decoupling_below_project_minimum"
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
    _set_decoupling_map(project, ic_decoupling_map())
    return project


def _set_decoupling_map(project: Path, decoupling_map: IcDecouplingMap) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"ic_decoupling_map": decoupling_map})}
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
        reason="Synthetic project records an IC decoupling minimum disposition.",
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
    finding = findings[0]
    assert finding.subject == "u1-vdd-decoupling: U1.1"
    assert finding.evidence["minimum_total_capacitance_pf"] == ("100000.0",)
    assert finding.evidence["requirement_sha256"]
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_minimum_fault_reaches_native_depth_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=ic_decoupling_netlist(("47nF",)),
        output_name=f"ic-decoupling-below-minimum-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.evidence["observed_total_capacitance_pf"] == ("47000",)
    assert finding.evidence["basis"] == (
        "Synthetic test requirement: minimum total nominal capacitance is 100 nF",
    )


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
def test_project_policy_controls_authored_minimum_finding(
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
            observed=ic_decoupling_netlist(("47nF",)),
            output_name="ic-decoupling-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact capacitance exception.",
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
        observed=ic_decoupling_netlist(("47nF",)),
        output_name=f"ic-decoupling-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == mode
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("values", "capacitor_references"),
    (
        pytest.param(("100nF",), ("C1",), id="exact-minimum"),
        pytest.param(("47nF", "53nF"), ("C1", "C2"), id="parallel-total-meets-minimum"),
    ),
)
def test_sufficient_capacitance_controls_remain_quiet(
    synthetic_project: Path,
    gate: ProjectGate,
    values: tuple[str, ...],
    capacitor_references: tuple[str, ...],
) -> None:
    _set_decoupling_map(
        synthetic_project,
        ic_decoupling_map(capacitor_references),
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=ic_decoupling_netlist(values),
        output_name=f"ic-decoupling-sufficient-{gate}-{len(values)}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("observed", "expected_issue"),
    (
        pytest.param(
            ic_decoupling_netlist(dnp_references=("C1",)),
            "DNP",
            id="dnp-capacitor",
        ),
        pytest.param(
            ic_decoupling_netlist(return_net="GND_ALT"),
            "C1.2",
            id="wrong-return-net",
        ),
        pytest.param(
            ic_decoupling_netlist(("Cload",)),
            "not a supported capacitance",
            id="unknown-capacitance",
        ),
    ),
)
def test_unverifiable_authored_minimum_remains_reviewable(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
    expected_issue: str,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"ic-decoupling-unverifiable-{gate}-{expected_issue}",
    )

    finding = _finding(report)
    assert finding.mode == "review"
    assert expected_issue in " ".join(finding.evidence["mapping_issues"])

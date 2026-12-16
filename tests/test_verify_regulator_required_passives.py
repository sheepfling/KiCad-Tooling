"""Carry the authored regulator-passive topology rule through project gates."""

from __future__ import annotations

import hashlib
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
from kicad_tooling.hwrepo.regulator_passive_models import RegulatorPassiveTopologyMap
from tests.test_regulator_feedback import regulator_netlist
from tests.test_regulator_required_passives import (
    RULE_ID,
    topology_map,
    with_alternate_passive,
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
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    project = create_component_peer_lint_project(tmp_path / "repository")
    _set_topology_map(project, topology_map())
    return project


def _set_topology_map(
    project: Path,
    requirements: RegulatorPassiveTopologyMap | None,
) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": policy.model_copy(
                    update={"regulator_passive_topology_map": requirements}
                )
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
        reason="Synthetic project records a regulator-passive topology disposition.",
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


def _finding(
    report: DesignLintReport, requirements: RegulatorPassiveTopologyMap
) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    expected_map_digest = hashlib.sha256(requirements.model_dump_json().encode("utf-8")).hexdigest()
    assert finding.subject == "U1: required passive topology differs"
    assert finding.evidence["topology_id"] == ("main-regulator",)
    assert finding.evidence["map_sha256"] == (expected_map_digest,)
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_mapped_regulator_passive_fault_reaches_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    requirements = topology_map()
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=regulator_netlist(),
        output_name=f"regulator-passive-missing-{gate}",
    )

    finding = _finding(report, requirements)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert any("C1 is absent or ambiguous" in issue for issue in finding.evidence["issues"])
    assert requirements.requirements[0].basis in finding.message
    assert report.netlist_sha256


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
def test_project_policy_controls_regulator_passive_finding(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    requirements = topology_map()
    observed = regulator_netlist()
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=observed,
            output_name="regulator-passive-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline, requirements).fingerprint,
                reason="Synthetic project approves this exact reviewed passive exception.",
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
        output_name=f"regulator-passive-policy-{decision}-{gate}",
    )

    finding = _finding(report, requirements)
    assert finding.mode == mode
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("requirements", "observed"),
    (
        pytest.param(
            topology_map(),
            regulator_netlist(with_compensation_capacitor=True),
            id="exact-required-topology",
        ),
        pytest.param(
            topology_map(include_alternative=True),
            with_alternate_passive(regulator_netlist()),
            id="explicitly-approved-alternative",
        ),
        pytest.param(
            topology_map(include_alternative=True),
            with_alternate_passive(regulator_netlist(with_compensation_capacitor=True)).model_copy(
                update={"dnp_components": ("C1",)}
            ),
            id="alternate-with-primary-marked-dnp",
        ),
    ),
)
def test_exact_and_authored_alternative_topologies_remain_quiet(
    synthetic_project: Path,
    gate: ProjectGate,
    requirements: RegulatorPassiveTopologyMap,
    observed: NetlistContract,
) -> None:
    _set_topology_map(synthetic_project, requirements)
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"regulator-passive-control-{gate}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}


def _wrong_net_netlist() -> NetlistContract:
    observed = regulator_netlist(with_compensation_capacitor=True)
    nets = dict(observed.nets)
    nets["REG_OUT"] = tuple(pin for pin in nets["REG_OUT"] if pin != "C1.1")
    nets["OTHER"] = ("C1.1",)
    return observed.model_copy(update={"nets": nets})


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("observed", "expected_issue"),
    (
        pytest.param(
            regulator_netlist(with_compensation_capacitor=True).model_copy(
                update={"dnp_components": ("C1",)}
            ),
            "C1 is marked DNP",
            id="dnp-required-passive",
        ),
        pytest.param(_wrong_net_netlist(), "C1.1 is assigned to OTHER", id="wrong-passive-net"),
    ),
)
def test_dnp_and_wrong_net_faults_remain_visible_through_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
    expected_issue: str,
) -> None:
    requirements = topology_map()
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"regulator-passive-boundary-{gate}-{expected_issue}",
    )

    finding = _finding(report, requirements)
    assert finding.mode == "review"
    assert any(expected_issue in issue for issue in finding.evidence["issues"])


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_mixed_fitted_topologies_remain_reviewable(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    requirements = topology_map(include_alternative=True)
    _set_topology_map(synthetic_project, requirements)
    observed = with_alternate_passive(regulator_netlist(with_compensation_capacitor=True))
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"regulator-passive-mixed-population-{gate}",
    )

    finding = _finding(report, requirements)
    assert any("unselected variant component" in issue for issue in finding.evidence["issues"])


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_unconfigured_topology_does_not_infer_requirements_from_values(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_topology_map(synthetic_project, None)
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=regulator_netlist(),
        output_name=f"regulator-passive-unconfigured-{gate}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}

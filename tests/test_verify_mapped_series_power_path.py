"""Carry authored series power-path mismatches through project gates."""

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
from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "power.mapped_series_path_mismatch"
PolicyDecision = Literal["review", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.rule_gate_integrity,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    project = create_component_peer_lint_project(tmp_path / "repository")
    _set_power_path_map(project, power_path_map())
    return project


def _set_power_path_map(project: Path, path_map: PowerPathMap) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"power_path_map": path_map})}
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
        reason="Synthetic project records a mapped power-path disposition.",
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
    assert finding.subject == "input-to-controller: required power path differs"
    assert finding.evidence["path"] == ("input-to-controller",)
    assert finding.evidence["start_endpoint"] == ("J1.1 on VIN",)
    assert finding.evidence["end_endpoint"] == ("U1.3 on VLOAD",)
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_mapped_power_path_mismatch_reaches_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    path_map = power_path_map()
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=power_path_netlist(fault="open-element"),
        output_name=f"mapped-power-path-fault-{gate}",
    )

    finding = _finding(report)
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert any("FB1.2 is assigned to FLOATING" in issue for issue in finding.evidence["issues"])
    assert finding.evidence["map_sha256"] == (power_path_map_sha256(path_map),)
    assert run.status == "EVALUATED"
    assert run.finding_count == 1
    assert run.map_sha256 == power_path_map_sha256(path_map)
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
def test_project_policy_controls_mapped_power_path_finding(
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
            observed=power_path_netlist(fault="open-element"),
            output_name="mapped-power-path-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project accepts this exact reviewed path exception.",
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
        observed=power_path_netlist(fault="open-element"),
        output_name=f"mapped-power-path-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == mode
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("two_elements", "fault"),
    (
        pytest.param(False, None, id="fitted-bead-control"),
        pytest.param(True, None, id="fitted-bead-and-fuse-control"),
    ),
)
def test_satisfied_series_path_controls_remain_quiet(
    synthetic_project: Path,
    gate: ProjectGate,
    two_elements: bool,
    fault: str | None,
) -> None:
    _set_power_path_map(synthetic_project, power_path_map(two_elements=two_elements))
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=power_path_netlist(fault=fault, two_elements=two_elements),
        output_name=f"mapped-power-path-control-{gate}-{two_elements}",
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert (run.status, run.finding_count) == ("EVALUATED", 0)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("fault", "expected_issue"),
    (
        pytest.param("dnp-element", "FB1 is marked DNP", id="dnp-bead"),
        pytest.param("wrong-element-symbol", "FB1 symbol is Device:L", id="wrong-symbol"),
        pytest.param("bypassed-element", "FB1.2 is assigned to VIN", id="bypassed-bead"),
    ),
)
def test_populated_identity_and_ordering_faults_remain_visible(
    synthetic_project: Path,
    gate: ProjectGate,
    fault: str,
    expected_issue: str,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=power_path_netlist(fault=fault),
        output_name=f"mapped-power-path-boundary-{gate}-{fault}",
    )

    finding = _finding(report)
    assert finding.mode == "review"
    assert any(expected_issue in issue for issue in finding.evidence["issues"])

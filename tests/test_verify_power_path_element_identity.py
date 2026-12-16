"""Carry optional mapped power element identity through project gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from kicad_tooling.hwrepo.power_path_models import power_path_map_sha256
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
)

RULE_ID = "power.mapped_series_path_mismatch"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("changed", (False, True), ids=("exact-control", "changed-part"))
def test_element_identity_reaches_project_gates(tmp_path: Path, gate: ProjectGate, changed: bool):
    project = create_component_peer_lint_project(tmp_path / "repository")
    path_map = power_path_map()
    path = path_map.paths[0]
    element = path.elements[0].model_copy(update={"value": "Ferrite bead", "part_id": "BEAD-001"})
    path_map = path_map.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"power_path_map": path_map})}
        ),
    )
    observed = power_path_netlist()
    bead = observed.components["FB1"].model_copy(
        update={"part_id": "BEAD-002" if changed else "BEAD-001"}
    )
    observed = observed.model_copy(update={"components": {**observed.components, "FB1": bead}})
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=f"identity-{gate}-{changed}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert run.map_sha256 == power_path_map_sha256(path_map)
    assert run.finding_count == int(changed)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(changed)
    if changed:
        assert "FB1 PART_ID is BEAD-002; expected BEAD-001" in findings[0].evidence["issues"]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("changed", (False, True), ids=("value-control", "changed-load-value"))
def test_endpoint_value_reaches_project_gates(tmp_path: Path, gate: ProjectGate, changed: bool):
    project = create_component_peer_lint_project(tmp_path / "repository")
    path_map = power_path_map()
    path = path_map.paths[0]
    endpoint = path.end.model_copy(
        update={"value": "Other controller" if changed else "Synthetic controller"}
    )
    path_map = path_map.model_copy(update={"paths": (path.model_copy(update={"end": endpoint}),)})
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"power_path_map": path_map})}
        ),
    )
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=power_path_netlist(),
        output_name=f"endpoint-{gate}-{changed}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert run.map_sha256 == power_path_map_sha256(path_map)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(changed)
    if changed:
        assert (
            "U1 value is Synthetic controller; expected Other controller"
            in findings[0].evidence["issues"]
        )


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("changed", (False, True), ids=("signature-control", "changed-function"))
def test_element_signature_reaches_project_gates(tmp_path: Path, gate: ProjectGate, changed: bool):
    project = create_component_peer_lint_project(tmp_path / "repository")
    path_map = power_path_map()
    path = path_map.paths[0]
    element = path.elements[0].model_copy(
        update={
            "side_a_function": "K" if changed else "A",
            "side_a_electrical_type": "passive",
        }
    )
    path_map = path_map.model_copy(
        update={"paths": (path.model_copy(update={"elements": (element,)}),)}
    )
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"power_path_map": path_map})}
        ),
    )
    observed = power_path_netlist().model_copy(
        update={"pin_functions": {"FB1.1": "A"}, "pin_electrical_types": {"FB1.1": "passive"}}
    )
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=f"signature-{gate}-{changed}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    run = next(item for item in report.mapped_check_runs if item.rule_id == RULE_ID)
    assert run.map_sha256 == power_path_map_sha256(path_map)
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(changed)
    if changed:
        assert "FB1.1 native pin function is A; expected K" in findings[0].evidence["issues"]

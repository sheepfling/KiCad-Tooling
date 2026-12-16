"""Carry authored oscillator output and receiver roles through project gates."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from tests.test_oscillator_output_paths import (
    oscillator_output_netlist,
    oscillator_output_path_map,
)
from tests.verify_component_peer_gate_support import (
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.output_load_path_mismatch"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_oscillator_pin_functions_reach_project_gates(tmp_path, gate) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = oscillator_output_path_map()
    (requirement,) = mapping.paths
    first, second = requirement.load_pins
    requirement = requirement.model_copy(
        update={
            "expected_output_function": "OUT",
            "load_pins": (first.model_copy(update={"expected_function": "CLK"}), second),
        }
    )
    mapping = mapping.model_copy(update={"paths": (requirement,)})
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"oscillator_output_path_map": mapping}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    observed = oscillator_output_netlist().model_copy(
        update={"pin_functions": {"X1.1": "IN", "U2.2": "DATA"}}
    )
    report = run_component_peer_lint_gate(
        project,
        rule_id="oscillator.output_load_path_mismatch",
        gate=gate,
        observed=observed,
        output_name=f"oscillator-functions-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(
        f for f in report.findings if f.rule_id == "oscillator.output_load_path_mismatch"
    )
    assert finding.evidence["issues"] == (
        "X1.1 function is IN; expected OUT",
        "U2.2 function is DATA; expected CLK",
    )
    run = next(item for item in report.mapped_check_runs if item.rule_id == finding.rule_id)
    assert run.netlist_sha256 == report.netlist_sha256
    assert run.finding_count == 1
    assert finding.mode == "review"

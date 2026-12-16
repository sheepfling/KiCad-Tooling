"""Verify authored crystal capacitor nodes through project gates."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from tests.test_crystal_capacitor_nodes import node_map
from tests.test_crystal_networks import crystal_netlist
from tests.verify_component_peer_gate_support import (
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_crystal_nodes_reach_project_gates(tmp_path, gate) -> None:
    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = node_map()
    (network,) = mapping.networks
    network = network.model_copy(
        update={
            "expected_oscillator_part_id": "SYNTHETIC-U1",
            "expected_oscillator_input_function": "XTAL_IN",
            "expected_oscillator_output_function": "XTAL_OUT",
        }
    )
    mapping = mapping.model_copy(update={"networks": (network,)})
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"crystal_network_map": mapping}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    observed = crystal_netlist()
    nets = dict(observed.nets)
    nets["OSC_IN"] = tuple("C2.1" if p == "C1.1" else p for p in nets["OSC_IN"])
    nets["OSC_OUT"] = tuple("C1.1" if p == "C2.1" else p for p in nets["OSC_OUT"])
    observed = observed.model_copy(update={"nets": nets})
    report = run_component_peer_lint_gate(
        project,
        rule_id="oscillator.crystal_load_network_mismatch",
        gate=gate,
        observed=observed,
        output_name=f"crystal-nodes-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(
        f for f in report.findings if f.rule_id == "oscillator.crystal_load_network_mismatch"
    )
    assert finding.evidence["capacitor_oscillator_nodes"] == ("C1=input", "C2=output")
    assert finding.evidence["expected_part_ids"] == ("U1=SYNTHETIC-U1",)
    assert finding.evidence["observed_part_ids"] == ("U1=unknown",)
    assert finding.evidence["observed_oscillator_functions"] == ("U1.1=unknown", "U1.2=unknown")
    assert report.crystal_network_coverage.netlist_sha256 == report.netlist_sha256

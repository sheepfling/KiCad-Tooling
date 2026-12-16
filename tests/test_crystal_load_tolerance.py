"""Check authored load capacitor tolerance in crystal networks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.test_crystal_networks import crystal_map, crystal_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


def test_capacitor_tolerance_exposes_load_range_fault() -> None:
    mapping = crystal_map()
    (network,) = mapping.networks
    caps = tuple(
        cap.model_copy(
            update={"tolerance_percent": 10.0, "tolerance_basis": "Synthetic capacitor limits"}
        )
        for cap in network.load_capacitors
    )
    mapping = mapping.model_copy(
        update={"networks": (network.model_copy(update={"load_capacitors": caps}),)}
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-crystal",
        observed=crystal_netlist(),
        netlist_sha256="a" * 64,
    )
    result = evaluate("synthetic-crystal", coach, DesignLintPolicy(crystal_network_map=mapping))
    (entry,) = result.crystal_network_coverage.entries
    assert entry.status == "OUT_OF_RANGE"
    assert entry.calculated_minimum_load_pf == pytest.approx(9.1)
    assert entry.calculated_maximum_load_pf == pytest.approx(12.9)
    finding = next(
        f for f in result.findings if f.rule_id == "oscillator.crystal_load_network_mismatch"
    )
    assert finding.evidence["capacitor_tolerance_percent"] == ("C1=10%", "C2=10%")


def test_partial_tolerance_is_rejected() -> None:
    network = crystal_map().networks[0]
    first, second = network.load_capacitors
    data = network.model_dump()
    data["load_capacitors"] = (
        {**first.model_dump(), "tolerance_percent": 1, "tolerance_basis": "Synthetic limit"},
        second.model_dump(),
    )
    with pytest.raises(ValidationError, match="Both crystal load capacitor tolerances"):
        type(network).model_validate(data)


def test_tolerance_control_with_wider_reviewed_window() -> None:
    mapping = crystal_map()
    (network,) = mapping.networks
    caps = tuple(
        cap.model_copy(
            update={"tolerance_percent": 10.0, "tolerance_basis": "Synthetic capacitor limits"}
        )
        for cap in network.load_capacitors
    )
    network = network.model_copy(
        update={
            "load_capacitors": caps,
            "minimum_target_load_pf": 9.1,
            "maximum_target_load_pf": 12.9,
        }
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-crystal",
        observed=crystal_netlist(),
        netlist_sha256="a" * 64,
    )
    result = evaluate(
        "synthetic-crystal",
        coach,
        DesignLintPolicy(crystal_network_map=mapping.model_copy(update={"networks": (network,)})),
    )
    assert result.crystal_network_coverage.entries[0].status == "COMPLETE"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_tolerance_reaches_project_gates(tmp_path, gate: str) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.project_models import ProjectTestContract
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = crystal_map()
    (network,) = mapping.networks
    caps = tuple(
        cap.model_copy(
            update={"tolerance_percent": 10.0, "tolerance_basis": "Synthetic capacitor limits"}
        )
        for cap in network.load_capacitors
    )
    mapping = mapping.model_copy(
        update={"networks": (network.model_copy(update={"load_capacitors": caps}),)}
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"crystal_network_map": mapping}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="oscillator.crystal_load_network_mismatch",
        gate=gate,
        observed=crystal_netlist(),
        output_name=f"crystal-tolerance-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(
        f for f in result.findings if f.rule_id == "oscillator.crystal_load_network_mismatch"
    )
    assert finding.evidence["capacitor_tolerance_percent"] == ("C1=10%", "C2=10%")
    assert result.crystal_network_coverage.netlist_sha256 == result.netlist_sha256

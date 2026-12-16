"""Bind asymmetric crystal load capacitors to authored oscillator nodes."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.crystal_network_models import CrystalNetworkMap
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.test_crystal_networks import crystal_map, crystal_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


def node_map() -> CrystalNetworkMap:
    mapping = crystal_map()
    (network,) = mapping.networks
    first, second = network.load_capacitors
    return mapping.model_copy(
        update={
            "networks": (
                network.model_copy(
                    update={
                        "load_capacitors": (
                            first.model_copy(update={"oscillator_node": "input"}),
                            second.model_copy(update={"oscillator_node": "output"}),
                        )
                    }
                ),
            )
        }
    )


@pytest.mark.parametrize("swapped", (False, True))
def test_capacitors_must_match_authored_nodes(swapped: bool) -> None:
    observed = crystal_netlist()
    if swapped:
        nets = dict(observed.nets)
        nets["OSC_IN"] = tuple("C2.1" if p == "C1.1" else p for p in nets["OSC_IN"])
        nets["OSC_OUT"] = tuple("C1.1" if p == "C2.1" else p for p in nets["OSC_OUT"])
        observed = observed.model_copy(update={"nets": nets})
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-crystal",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate("synthetic-crystal", coach, DesignLintPolicy(crystal_network_map=node_map()))
    (entry,) = report.crystal_network_coverage.entries
    assert entry.status == ("INCOMPLETE" if swapped else "COMPLETE")
    assert entry.capacitor_oscillator_nodes == {"C1": "input", "C2": "output"}
    if swapped:
        assert any("must connect to the oscillator" in issue for issue in entry.issues)


def test_node_binding_requires_both_distinct_nodes() -> None:
    mapping = crystal_map()
    data = mapping.model_dump()
    data["networks"][0]["load_capacitors"][0]["oscillator_node"] = "input"
    with pytest.raises(ValidationError, match="input and output together"):
        CrystalNetworkMap.model_validate(data)

"""Review unlisted capacitors bridging crystal signal nodes."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from tests.test_crystal_networks import crystal_map, crystal_netlist, report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


@pytest.mark.parametrize("connection", ("bridge", "unrelated", "dnp"))
def test_extra_capacitor_signal_bridge(connection: str) -> None:
    observed = crystal_netlist()
    components = dict(observed.components)
    components["C3"] = ComponentContract(value="2pF", footprint="Synthetic:0603")
    nets = dict(observed.nets)
    nets["OSC_IN"] = (*nets["OSC_IN"], "C3.1")
    destination = "OTHER" if connection == "unrelated" else "OSC_OUT"
    nets[destination] = (*nets.get(destination, ()), "C3.2")
    observed = observed.model_copy(
        update={
            "components": components,
            "nets": nets,
            "component_pin_numbers": {**observed.component_pin_numbers, "C3": ("1", "2")},
            "dnp_components": ("C3",) if connection == "dnp" else (),
        }
    )
    result = report(observed, crystal_map())
    (entry,) = result.crystal_network_coverage.entries
    assert entry.status == ("INCOMPLETE" if connection == "bridge" else "COMPLETE")
    assert entry.extra_capacitor_references == (("C3",) if connection == "bridge" else ())
    if connection == "bridge":
        assert entry.extra_capacitor_pin_nets["C3"] == ("C3.1 -> OSC_IN", "C3.2 -> OSC_OUT")

"""Unknown fitted capacitor values remain visible in crystal networks."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from tests.test_crystal_networks import crystal_map, crystal_netlist, report

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


@pytest.mark.parametrize("case", ("reference", "bridge", "dnp", "unrelated"))
def test_unknown_crystal_capacitor_branch_is_reviewed(case: str) -> None:
    observed = crystal_netlist()
    nets = dict(observed.nets)
    nets["OSC_IN"] = (*nets["OSC_IN"], "C3.1")
    target = "GND" if case == "reference" else "OTHER" if case == "unrelated" else "OSC_OUT"
    nets[target] = (*nets.get(target, ()), "C3.2")
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {
                **observed.components,
                "C3": ComponentContract(value="unknown", footprint="Synthetic:0603"),
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "C3": ("1", "2")},
            "dnp_components": ("C3",) if case == "dnp" else (),
        }
    )
    (entry,) = report(observed, crystal_map()).crystal_network_coverage.entries
    assert entry.status == ("INCOMPLETE" if case in ("reference", "bridge") else "COMPLETE")
    assert entry.extra_capacitor_references == (("C3",) if case in ("reference", "bridge") else ())


@pytest.mark.parametrize("case", ("bridge", "reference", "dnp", "unrelated", "other-symbol"))
def test_custom_reference_crystal_capacitor_symbol(case: str) -> None:
    observed = crystal_netlist()
    nets = dict(observed.nets)
    nets["OSC_IN"] = (*nets["OSC_IN"], "X3.1")
    target = "GND" if case == "reference" else "OTHER" if case == "unrelated" else "OSC_OUT"
    nets[target] = (*nets.get(target, ()), "X3.2")
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {
                **observed.components,
                "X3": ComponentContract(value="unknown", footprint="Synthetic:0603"),
            },
            "component_symbols": {
                **observed.component_symbols,
                "X3": "Synthetic:Block" if case == "other-symbol" else "Synthetic:Capacitor",
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "X3": ("1", "2")},
            "dnp_components": ("X3",) if case == "dnp" else (),
        }
    )
    (entry,) = report(observed, crystal_map()).crystal_network_coverage.entries
    assert entry.status == ("INCOMPLETE" if case in ("bridge", "reference") else "COMPLETE")
    assert entry.extra_capacitor_references == (("X3",) if case in ("bridge", "reference") else ())


@pytest.mark.parametrize(
    ("value", "expected"), (("18pF", "COMPLETE"), ("18." + "0" * 65 + "1pF", "OUT_OF_RANGE"))
)
def test_crystal_load_boundary_uses_exact_capacitance(value: str, expected: str) -> None:
    mapping = crystal_map()
    (network,) = mapping.networks
    network = network.model_copy(
        update={
            "minimum_stray_capacitance_pf": 0,
            "maximum_stray_capacitance_pf": 0,
            "minimum_target_load_pf": 9,
            "maximum_target_load_pf": 9,
        }
    )
    mapping = mapping.model_copy(update={"networks": (network,)})
    (entry,) = report(crystal_netlist(c1_value=value), mapping).crystal_network_coverage.entries
    assert entry.status == expected
    assert entry.calculated_minimum_load_pf == entry.calculated_maximum_load_pf == 9

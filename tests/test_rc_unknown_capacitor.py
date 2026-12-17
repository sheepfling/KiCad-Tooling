"""Review unparsed fitted capacitor branches on mapped RC nodes."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize("case", ("unknown", "dnp", "unrelated", "known"))
def test_rc_capacitor_branch_population_and_value(case: str) -> None:
    observed = rc_filter_netlist(fault="extra-parallel-capacitor")
    components = dict(observed.components)
    components["C2"] = ComponentContract(
        value="10nF" if case == "known" else "unknown", footprint="Synthetic:0603"
    )
    nets = dict(observed.nets)
    if case == "unrelated":
        nets["GND"] = tuple(pin for pin in nets["GND"] if pin != "C2.2")
        nets["AUX"] = ("C2.2",)
        for net in ("FILTER_OUT", "FILTER_IN"):
            nets[net] = tuple(pin for pin in nets[net] if pin != "C2.1" and pin != "C2.2")
    observed = observed.model_copy(
        update={
            "components": components,
            "nets": nets,
            "dnp_components": ("C2",) if case == "dnp" else (),
        }
    )
    (entry,) = scan_rc_filter_map(rc_filter_map(), observed, "a" * 64).entries
    assert entry.status == ("INCOMPLETE" if case in ("unknown", "known") else "COMPLETE")
    assert entry.unlisted_parallel_components == (("C2",) if case in ("unknown", "known") else ())


@pytest.mark.parametrize("case", ("recognized", "unknown-symbol", "dnp", "unrelated"))
def test_custom_capacitor_symbol_on_rc_nodes(case: str) -> None:
    observed = rc_filter_netlist(fault="extra-parallel-capacitor")
    components = dict(observed.components)
    components["X2"] = components.pop("C2")
    symbols = dict(observed.component_symbols)
    symbols.pop("C2")
    symbols["X2"] = "Synthetic:Capacitor" if case != "unknown-symbol" else "Synthetic:Block"
    inventories = dict(observed.component_pin_numbers)
    inventories["X2"] = inventories.pop("C2")
    nets = {
        net: tuple(pin.replace("C2.", "X2.") for pin in pins) for net, pins in observed.nets.items()
    }
    if case == "unrelated":
        nets["GND"] = tuple(pin for pin in nets["GND"] if pin != "X2.2")
        nets["AUX"] = ("X2.2",)
        for net in ("FILTER_OUT", "FILTER_IN"):
            nets[net] = tuple(pin for pin in nets[net] if pin != "X2.1" and pin != "X2.2")
    observed = observed.model_copy(
        update={
            "components": components,
            "component_symbols": symbols,
            "component_pin_numbers": inventories,
            "nets": nets,
            "dnp_components": ("X2",) if case == "dnp" else (),
        }
    )
    (entry,) = scan_rc_filter_map(rc_filter_map(), observed, "a" * 64).entries
    assert entry.status == ("INCOMPLETE" if case == "recognized" else "COMPLETE")
    assert entry.unlisted_parallel_components == (("X2",) if case == "recognized" else ())

"""Review unparsed and zero-ohm branches across mapped RC nodes."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize("case", ("unknown", "zero", "dnp", "unrelated"))
def test_rc_extra_resistor_branches_remain_visible(case: str) -> None:
    observed = rc_filter_netlist(fault="extra-parallel-resistor")
    components = dict(observed.components)
    components["R2"] = ComponentContract(
        value="0R" if case == "zero" else "unknown", footprint="Synthetic:0603"
    )
    nets = dict(observed.nets)
    if case == "unrelated":
        nets["GND"] = tuple(pin for pin in nets["GND"] if pin != "R2.2")
        nets["AUX"] = ("R2.2",)
        for net in ("FILTER_OUT", "FILTER_IN"):
            nets[net] = tuple(pin for pin in nets[net] if pin != "R2.1" and pin != "R2.2")
    observed = observed.model_copy(
        update={
            "components": components,
            "nets": nets,
            "dnp_components": ("R2",) if case == "dnp" else (),
        }
    )
    (entry,) = scan_rc_filter_map(rc_filter_map(), observed, "a" * 64).entries
    assert entry.status == ("INCOMPLETE" if case in ("unknown", "zero") else "COMPLETE")
    assert entry.unlisted_parallel_components == (("R2",) if case in ("unknown", "zero") else ())


@pytest.mark.parametrize("case", ("unknown", "dnp", "unrelated"))
def test_custom_reference_resistor_with_unknown_value(case: str) -> None:
    observed = rc_filter_netlist(fault="extra-parallel-resistor")
    components = dict(observed.components)
    components["X2"] = components.pop("R2").model_copy(update={"value": "unknown"})
    symbols = dict(observed.component_symbols)
    symbols["X2"] = symbols.pop("R2")
    inventories = dict(observed.component_pin_numbers)
    inventories["X2"] = inventories.pop("R2")
    nets = {
        net: tuple(pin.replace("R2.", "X2.") for pin in pins) for net, pins in observed.nets.items()
    }
    if case == "unrelated":
        nets["FILTER_OUT"] = tuple(pin for pin in nets["FILTER_OUT"] if pin != "X2.2")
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
    assert entry.status == ("INCOMPLETE" if case == "unknown" else "COMPLETE")
    assert entry.unlisted_parallel_components == (("X2",) if case == "unknown" else ())


@pytest.mark.parametrize("case", ("connected", "dnp", "unrelated"))
def test_custom_reference_known_resistor(case: str) -> None:
    observed = rc_filter_netlist(fault="extra-parallel-resistor")
    components = dict(observed.components)
    components["X2"] = components.pop("R2")
    symbols = dict(observed.component_symbols)
    symbols.pop("R2")
    symbols["X2"] = "device:r"
    inventories = dict(observed.component_pin_numbers)
    inventories["X2"] = inventories.pop("R2")
    nets = {
        net: tuple(pin.replace("R2.", "X2.") for pin in pins) for net, pins in observed.nets.items()
    }
    if case == "unrelated":
        nets["FILTER_OUT"] = tuple(pin for pin in nets["FILTER_OUT"] if pin != "X2.2")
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
    assert entry.status == ("INCOMPLETE" if case == "connected" else "COMPLETE")
    assert entry.unlisted_parallel_components == (("X2",) if case == "connected" else ())

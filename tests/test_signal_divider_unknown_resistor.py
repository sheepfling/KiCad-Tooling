"""Unknown fitted resistor values must not disappear from divider topology."""

import pytest

from kicad_tooling.hwrepo.resistor_inventory import unparsed_resistors_on_net
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


@pytest.mark.parametrize("case", ("unknown", "dnp", "unrelated", "zero"))
def test_extra_resistor_value_and_population_do_not_hide_loading(case: str) -> None:
    observed = signal_divider_netlist(fault="unmapped-load")
    components = dict(observed.components)
    components["R3"] = components["R3"].model_copy(
        update={"value": "0R" if case == "zero" else "unresolved"}
    )
    nets = dict(observed.nets)
    if case == "unrelated":
        nets["ADC_IN"] = tuple(pin for pin in nets["ADC_IN"] if pin != "R3.1")
        nets["AUX"] = ("R3.1",)
    observed = observed.model_copy(
        update={
            "components": components,
            "nets": nets,
            "dnp_components": ("R3",) if case == "dnp" else (),
        }
    )
    (entry,) = scan_signal_divider_map(signal_divider_map(), observed, "a" * 64).entries
    assert entry.status == ("INCOMPLETE" if case in ("unknown", "zero") else "COMPLETE")
    if case == "unknown":
        assert any("unsupported values" in issue and "R3" in issue for issue in entry.issues)


@pytest.mark.parametrize("pin", ("R3.1", "R3.2"))
def test_open_unknown_resistor_cannot_establish_a_loading_branch(pin: str) -> None:
    source = signal_divider_netlist(fault="unmapped-load")
    source = source.model_copy(
        update={
            "components": {
                **source.components,
                "R3": source.components["R3"].model_copy(update={"value": "unresolved"}),
            }
        }
    )
    contradictory = source.model_copy(update={"unconnected_nets": {"open": (pin.lower(),)}})
    assert unparsed_resistors_on_net(source, "ADC_IN") == ("R3",)
    assert not unparsed_resistors_on_net(contradictory, "ADC_IN")

"""Control driver checks require fitted, connected native endpoints."""

import pytest

from kicad_tooling.hwrepo.control_input_checks import control_input_checks
from kicad_tooling.hwrepo.control_input_inventory import (
    connected_control_inputs_without_visible_rail_resistor,
    unconnected_control_inputs,
)
from tests.design_lint_fixtures import control_input_pins
from tests.test_control_inputs import control_netlist, control_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.interface_lint]


def _checks(source):
    return {
        item.id.rsplit("/", 1)[-1]: item
        for item in control_input_checks(control_requirement(), source)
    }


def test_dnp_undeclared_driver_does_not_contend():
    source = control_netlist(fault="extra-output")
    assert _checks(source)["drivers"].status == "FAIL"
    source = source.model_copy(update={"dnp_components": ("u4",)})
    assert _checks(source)["drivers"].status == "PASS"


@pytest.mark.parametrize("fault", ("dnp", "open", "absent"))
def test_unavailable_approved_driver_cannot_satisfy_shared_policy(fault):
    source = control_netlist()
    if fault == "dnp":
        source = source.model_copy(update={"dnp_components": ("U3",)})
    elif fault == "open":
        source = source.model_copy(update={"unconnected_nets": {"open": ("U3.1",)}})
    else:
        source = source.model_copy(
            update={"components": {k: v for k, v in source.components.items() if k != "U3"}}
        )
    rows = _checks(source)
    assert rows["endpoints"].status == "FAIL"
    assert rows["drivers"].status == "FAIL"


def test_native_open_control_is_reported_as_unconnected():
    source = control_input_pins(connected=True, visible_bias=False)
    pin = "U1.1"
    opened = source.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert pin in {item.pin for item in unconnected_control_inputs(opened)}
    assert pin not in {
        control.pin
        for gap in connected_control_inputs_without_visible_rail_resistor(opened)
        for control in gap.controls
    }


@pytest.mark.parametrize("field", ("components", "component_symbols", "pin_electrical_types"))
def test_ambiguous_approved_driver_identity_cannot_pass(field):
    source = control_netlist()
    assert _checks(source)["endpoints"].status == "PASS"
    mapping = getattr(source, field)
    key = "U3.1" if field == "pin_electrical_types" else "U3"
    changed = source.model_copy(update={field: {**mapping, key.lower(): mapping[key]}})
    assert _checks(changed)["endpoints"].status == "FAIL"

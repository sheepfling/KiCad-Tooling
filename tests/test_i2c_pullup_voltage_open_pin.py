"""Native open evidence cannot establish I2C voltage coverage."""

import pytest

from kicad_tooling.hwrepo.i2c_pullup_contract import i2c_pullup_checks
from tests.electrical_i2c_support import (
    i2c_pullup_voltage_requirement,
    i2c_series_pullup_netlist,
)
from tests.test_i2c_pullup_voltage_coverage import coverage

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def test_open_sda_pin_cannot_be_reported_as_voltage_covered():
    source = i2c_series_pullup_netlist()
    spec = i2c_pullup_voltage_requirement()
    assert any(
        "U1.1" in entry.covered_input_pins for entry in coverage(source, spec).voltage_entries
    )
    opened = source.model_copy(update={"unconnected_nets": {"open": ("U1.1",)}})
    assert all(
        "U1.1" not in entry.covered_input_pins for entry in coverage(opened, spec).voltage_entries
    )
    checks = i2c_pullup_checks(spec, opened)
    assert any(
        item.status == "FAIL" and "U1.1" in item.detail
        for item in checks
        if item.id.endswith("/voltage-compatibility")
    )


@pytest.mark.parametrize("pin", ("R10.1", "R10.2", "R11.1", "R11.2"))
def test_open_series_resistor_pin_invalidates_authored_path(pin):
    source = i2c_series_pullup_netlist()
    spec = i2c_pullup_voltage_requirement()
    baseline = i2c_pullup_checks(spec, source)
    opened = source.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    checks = i2c_pullup_checks(spec, opened)
    assert any(item.status == "PASS" and item.id.endswith("/sda") for item in baseline)
    assert any(item.status == "FAIL" and pin in item.detail for item in checks)

"""Native open evidence cannot establish I2C voltage coverage."""

import pytest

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

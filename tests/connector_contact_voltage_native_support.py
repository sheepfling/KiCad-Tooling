"""Assertions for native connector contact voltage evidence."""

from collections.abc import Mapping
from typing import Any


def assert_contact_voltage_events(results: Mapping[str, Mapping[str, Any]]) -> None:
    """Check the independently exercised voltage control and fault."""
    control = results["connector-contact-rating-fixture/control"]
    assert control["ambient_control_status"] == "PASS"
    assert control["ambient_fault_status"] == "FAIL"
    assert control["train_thermal_fault_status"] == "FAIL"
    assert control["external_heat_fault_status"] == "FAIL"
    assert control["thermal_control_status"] == "PASS"
    assert control["thermal_fault_status"] == "FAIL"
    assert control["energy_control_status"] == "PASS"
    assert control["energy_fault_status"] == "FAIL"
    assert control["rms_control_status"] == "PASS"
    assert control["rms_fault_status"] == "FAIL"
    assert control["pulse_control_status"] == "PASS"
    assert control["pulse_fault_status"] == "FAIL"
    assert control["loss_control_status"] == "PASS"
    assert control["loss_fault_status"] == "FAIL"
    assert control["voltage_status"] == "PASS"
    assert control["voltage_fault_status"] == "FAIL"
    assert control["reference_function_control_status"] == "PASS"
    assert control["reference_function_fault_status"] == "FAIL"
    assert results["connector-contact-rating-fixture/over-limit-fault"]["voltage_status"] == "PASS"

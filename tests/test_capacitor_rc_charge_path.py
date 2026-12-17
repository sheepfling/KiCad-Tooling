"""Synthetic native series charge-path checks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_path_models import CapacitorChargeResistor
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_path import discharge_path_netlist
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def charge_resistor():
    return CapacitorChargeResistor(
        reference="R1",
        expected_footprint="Resistor_SMD:R_0603",
        expected_part_id="RES-1K",
        pins=("R1.1", "R1.2"),
        nets=("SOURCE", "VINPUT"),
    )


def charge_path_netlist():
    observed = discharge_path_netlist()
    return observed.model_copy(
        update={
            "nets": {
                "SOURCE": ("R1.1",),
                "VINPUT": ("C1.1", "R1.2"),
                "GND": ("C1.2",),
            }
        }
    )


def charge_path_checks(observed):
    spec = requirement()
    envelope = charge_envelope().model_copy(update={"resistor": charge_resistor()})
    entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )


def test_charge_path_passes():
    checks = charge_path_checks(charge_path_netlist())
    assert next(c for c in checks if c.id.endswith("/rc-charge-path")).status == "PASS"
    assert next(c for c in checks if c.id.endswith("/rc-charge-time")).status == "PASS"


def test_charge_path_faults_suppress_calculations():
    observed = charge_path_netlist()
    for change in (
        {"dnp_components": ("R1",)},
        {"component_symbols": {**observed.component_symbols, "R1": "Device:C"}},
        {"nets": {**observed.nets, "OTHER": ("R1.2",)}},
        {"nets": {"SOURCE": ("R1.1",), "VINPUT": ("C1.1",), "GND": ("C1.2", "R1.2")}},
    ):
        checks = charge_path_checks(observed.model_copy(update=change))
        assert next(c for c in checks if c.id.endswith("/rc-charge-path")).status == "FAIL"
        assert (
            next(c for c in checks if c.id.endswith("/rc-charge-time")).status == "NOT_APPLICABLE"
        )


def test_charge_path_requires_distinct_owned_pins_and_nets():
    resistor = charge_resistor()
    for change in ({"pins": ("R1.1", "R2.2")}, {"nets": ("VINPUT", "VINPUT")}):
        with pytest.raises(ValidationError):
            CapacitorChargeResistor.model_validate({**resistor.model_dump(), **change})

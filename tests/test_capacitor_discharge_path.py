"""Verify exact native identity and connectivity of a mapped discharge resistor."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_discharge_path_models import CapacitorDischargeResistor
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def discharge_resistor():
    return CapacitorDischargeResistor(
        reference="R1",
        expected_symbol="Device:R",
        expected_footprint="Resistor_SMD:R_0603",
        expected_part_id="RES-1K",
        pins=("R1.1", "R1.2"),
    )


def discharge_path_netlist():
    observed = netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": ComponentContract(
                    value="1k", footprint="Resistor_SMD:R_0603", part_id="RES-1K"
                ),
            },
            "component_symbols": {**observed.component_symbols, "R1": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R1": ("1", "2")},
            "nets": {"VINPUT": ("C1.1", "R1.1"), "GND": ("C1.2", "R1.2")},
        }
    )


def path_checks(observed):
    spec = requirement()
    envelope = discharge_envelope().model_copy(update={"resistor": discharge_resistor()})
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )


def test_mapped_path_passes_and_time_is_evaluated():
    checks = path_checks(discharge_path_netlist())
    assert next(c for c in checks if c.id.endswith("/discharge-path")).status == "PASS"
    assert next(c for c in checks if c.id.endswith("/discharge-time")).status == "PASS"


def test_unfitted_wrong_identity_and_open_paths_do_not_pass():
    observed = discharge_path_netlist()
    for change in (
        {"dnp_components": ("R1",)},
        {"component_symbols": {**observed.component_symbols, "R1": "Device:C"}},
        {"nets": {"VINPUT": ("C1.1", "R1.1"), "GND": ("C1.2",)}},
        {"nets": {**observed.nets, "OTHER": ("R1.2",)}},
    ):
        checks = path_checks(observed.model_copy(update=change))
        assert next(c for c in checks if c.id.endswith("/discharge-path")).status == "FAIL"
        assert (
            next(c for c in checks if c.id.endswith("/discharge-time")).status == "NOT_APPLICABLE"
        )


def test_resistor_requires_distinct_owned_pins():
    resistor = discharge_resistor()
    with pytest.raises(ValidationError, match="distinct"):
        CapacitorDischargeResistor.model_validate(
            {**resistor.model_dump(), "pins": ("R1.1", "R2.2")}
        )

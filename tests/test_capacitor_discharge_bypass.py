"""Bounded bypass checks for a mapped discharge resistor."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.test_capacitor_discharge_path import discharge_path_netlist, discharge_resistor
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "value,dnp,expected",
    (
        (None, False, "PASS"),
        ("0.2", False, "FAIL"),
        ("unknown", False, "NOT_RUN"),
        ("0.2", True, "PASS"),
        ("100", False, "PASS"),
    ),
)
def test_discharge_bypass_controls(value, dnp, expected):
    observed = discharge_path_netlist()
    if value is not None:
        observed = observed.model_copy(
            update={
                "components": {
                    **observed.components,
                    "R2": ComponentContract(value=value, footprint="Synthetic:R"),
                },
                "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
                "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
                "nets": {"VINPUT": ("C1.1", "R1.1", "R2.1"), "GND": ("C1.2", "R1.2", "R2.2")},
                "dnp_components": ("R2",) if dnp else (),
            }
        )
    spec = requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "bypass": CapacitorResistiveBypass(maximum_resistance_ohm=1, basis="Synthetic limit"),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    assert next(c for c in checks if c.id.endswith("/discharge-bypass")).status == expected
    assert next(c for c in checks if c.id.endswith("/discharge-time")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


def test_discharge_bypass_requires_resistor():
    envelope = discharge_envelope()
    with pytest.raises(ValidationError, match="mapped resistor"):
        type(envelope).model_validate(
            {**envelope.model_dump(), "bypass": {"maximum_resistance_ohm": 1, "basis": "Synthetic"}}
        )


def test_partial_bridge_prevents_discharge_time_pass():
    observed = discharge_path_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R2": ComponentContract(value="0.2", footprint="Synthetic:R"),
            },
            "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
            "nets": {**observed.nets, "VINPUT": ("C1.1", "R1.1", "R2.1")},
        }
    )
    spec = requirement()
    envelope = discharge_envelope().model_copy(
        update={
            "resistor": discharge_resistor(),
            "bypass": CapacitorResistiveBypass(maximum_resistance_ohm=1, basis="Synthetic"),
        }
    )
    entry = spec.requirements[0].model_copy(update={"discharge_time": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    bypass = next(c for c in checks if c.id.endswith("/discharge-bypass"))
    assert bypass.status == "NOT_RUN" and "R2" in bypass.detail
    assert next(c for c in checks if c.id.endswith("/discharge-time")).status == "NOT_APPLICABLE"

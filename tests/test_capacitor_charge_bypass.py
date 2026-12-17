"""Bounded bypass checks for a mapped RC charging resistor."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _checks(value=None, *, dnp=False, chain=False):
    observed = charge_path_netlist()
    if value is not None:
        components = dict(observed.components)
        components["R2"] = ComponentContract(value=value, footprint="Synthetic:R")
        symbols = {**observed.component_symbols, "R2": "Device:R"}
        inventory = {**observed.component_pin_numbers, "R2": ("1", "2")}
        nets = dict(observed.nets)
        nets["SOURCE"] += ("R2.1",)
        if chain:
            components["R3"] = ComponentContract(value="0.1", footprint="Synthetic:R")
            symbols["R3"] = "Device:R"
            inventory["R3"] = ("1", "2")
            nets["MID"] = ("R2.2", "R3.1")
            nets["VINPUT"] += ("R3.2",)
        else:
            nets["VINPUT"] += ("R2.2",)
        observed = observed.model_copy(
            update={
                "components": components,
                "component_symbols": symbols,
                "component_pin_numbers": inventory,
                "nets": nets,
                "dnp_components": ("R2",) if dnp else (),
            }
        )
    spec = requirement()
    charge = charge_envelope().model_copy(
        update={
            "resistor": charge_resistor(),
            "bypass": CapacitorResistiveBypass(
                maximum_parts=2, maximum_resistance_ohm=1, basis="Synthetic bypass bound"
            ),
        }
    )
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )


@pytest.mark.parametrize(
    "value,dnp,chain,expected",
    (
        (None, False, False, "PASS"),
        ("0", False, False, "FAIL"),
        ("0.5", False, True, "FAIL"),
        ("2", False, True, "PASS"),
        ("unknown", False, False, "NOT_RUN"),
        ("0", True, False, "PASS"),
    ),
)
def test_charge_bypass_screen(value, dnp, chain, expected):
    checks = _checks(value, dnp=dnp, chain=chain)
    assert next(c for c in checks if c.id.endswith("/rc-charge-bypass")).status == expected
    assert next(c for c in checks if c.id.endswith("/rc-charge-time")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


def test_bypass_requires_mapped_resistor():
    charge = charge_envelope()
    with pytest.raises(ValidationError, match="mapped resistor"):
        type(charge).model_validate(
            {
                **charge.model_dump(),
                "bypass": {"maximum_resistance_ohm": 1, "basis": "Synthetic"},
            }
        )

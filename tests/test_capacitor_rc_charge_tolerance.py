"""Synthetic charge resistance and tolerance reconciliation."""

import pytest
from pydantic import ValidationError

from tests.test_capacitor_rc_charge_path import (
    charge_path_checks,
    charge_path_netlist,
    charge_resistor,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def tolerant_charge_netlist(value):
    observed = charge_path_netlist()
    part = observed.components["R1"].model_copy(update={"value": value})
    return observed.model_copy(update={"components": {**observed.components, "R1": part}})


def test_native_value_within_charge_bounds():
    # Use the same authored envelope and path as the charge-path controls.
    from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
    from tests.test_capacitor_rc_charge import charge_envelope
    from tests.test_component_voltage_ratings import requirement

    resistor = charge_resistor().model_copy(
        update={
            "tolerance_fraction": 0.1,
            "tolerance_basis": "Synthetic tolerance",
        }
    )
    envelope = charge_envelope().model_copy(update={"resistor": resistor})
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
    spec = spec.model_copy(update={"requirements": (entry,)})
    for value, expected in (("150", "PASS"), ("100", "FAIL"), ("200", "FAIL"), ("unknown", "FAIL")):
        checks = component_voltage_rating_checks(spec, tolerant_charge_netlist(value))
        assert next(c for c in checks if c.id.endswith("/rc-charge-path")).status == expected
        assert next(c for c in checks if c.id.endswith("/rc-charge-time")).status == (
            "PASS" if expected == "PASS" else "NOT_APPLICABLE"
        )


def test_tolerance_requires_basis_and_valid_fraction():
    resistor = charge_resistor()
    for update in (
        {"tolerance_fraction": 0.1},
        {"tolerance_fraction": 1, "tolerance_basis": "Synthetic"},
    ):
        with pytest.raises(ValidationError):
            type(resistor).model_validate({**resistor.model_dump(), **update})


def test_path_without_tolerance_remains_optional():
    assert (
        next(
            c for c in charge_path_checks(charge_path_netlist()) if c.id.endswith("/rc-charge-path")
        ).status
        == "PASS"
    )

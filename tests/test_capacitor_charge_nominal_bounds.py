"""Reconcile fitted charge resistance with the reviewed envelope."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from kicad_tooling.hwrepo.capacitor_rc_charge_path_models import CapacitorChargeResistor
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_capacitor_rc_charge_path import charge_path_netlist, charge_resistor
from tests.test_component_voltage_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def _resistor():
    return CapacitorChargeResistor.model_validate(
        {
            **charge_resistor().model_dump(),
            "minimum_nominal_ohm": 100,
            "maximum_nominal_ohm": 200,
            "value_basis": "Synthetic nominal range",
        }
    )


@pytest.mark.parametrize(
    ("value", "expected"), [("100", "PASS"), ("200", "PASS"), ("201", "FAIL"), ("unknown", "FAIL")]
)
def test_nominal_value_gates_charge_calculations(value: str, expected: str) -> None:
    observed = charge_path_netlist()
    part = observed.components["R1"].model_copy(update={"value": value})
    observed = observed.model_copy(update={"components": {**observed.components, "R1": part}})
    envelope = CapacitorRcCharge.model_validate(
        {**charge_envelope().model_dump(), "resistor": _resistor()}
    )
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), observed
    )
    assert next(c for c in checks if c.id.endswith("/rc-charge-path")).status == expected
    assert next(c for c in checks if c.id.endswith("/rc-charge-time")).status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )


def test_nominal_bounds_require_basis_order_and_series_scope() -> None:
    resistor = _resistor()
    for change in ({"value_basis": None}, {"minimum_nominal_ohm": 201}):
        with pytest.raises(ValidationError):
            CapacitorChargeResistor.model_validate({**resistor.model_dump(), **change})
    envelope = charge_envelope()
    with pytest.raises(ValidationError, match="fit the series bounds"):
        CapacitorRcCharge.model_validate(
            {**envelope.model_dump(), "resistor": resistor, "maximum_series_resistance_ohm": 150}
        )

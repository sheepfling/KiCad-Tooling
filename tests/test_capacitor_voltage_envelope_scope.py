"""RC voltage envelopes must fit the declared capacitor stress."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_discharge_time import discharge_envelope
from tests.test_capacitor_rc_charge import charge_envelope
from tests.test_component_constant_power_hold_up import constant_power
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "stress,charge,discharge", ((15, "PASS", "PASS"), (12, "FAIL", "PASS"), (9, "FAIL", "FAIL"))
)
def test_rc_voltage_stress_covers_source_and_initial_bounds(
    stress: float, charge: str, discharge: str
) -> None:
    spec = requirement(maximum_expected_voltage_v=stress)
    entry = spec.requirements[0].model_copy(
        update={
            "rc_charge": charge_envelope().model_copy(
                update={
                    "maximum_initial_voltage_v": 15,
                    "initial_voltage_basis": "Synthetic precharge",
                }
            ),
            "discharge_time": discharge_envelope(),
        }
    )
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/rc-charge-voltage-envelope")).status == charge
    assert (
        next(c for c in checks if c.id.endswith("/discharge-voltage-envelope")).status == discharge
    )
    missing = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert all(
        c.status == "NOT_APPLICABLE"
        for c in missing
        if c.id.endswith("/voltage-envelope") or c.id.endswith("-voltage-envelope")
    )


def test_source_voltage_is_checked_without_precharge() -> None:
    spec = requirement(maximum_expected_voltage_v=11)
    entry = spec.requirements[0].model_copy(update={"rc_charge": charge_envelope()})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    check = next(c for c in checks if c.id.endswith("/rc-charge-voltage-envelope"))
    assert check.status == "FAIL" and check.observed == 12


@pytest.mark.parametrize(("stress", "expected"), ((10, "PASS"), (9, "FAIL")))
def test_hold_up_initial_voltage_cannot_exceed_declared_stress(
    stress: float, expected: str
) -> None:
    spec = requirement(maximum_expected_voltage_v=stress)
    entry = spec.requirements[0].model_copy(
        update={"hold_up_envelope": hold_up(0.02), "constant_power_hold_up": constant_power(0.0072)}
    )
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_voltage_rating_checks(spec, netlist())
    for name in ("hold-up-voltage-envelope", "constant-power-voltage-envelope"):
        assert next(c for c in checks if c.id.endswith("/" + name)).status == expected
    missing = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert all(c.status == "NOT_APPLICABLE" for c in missing if c.id.endswith("-voltage-envelope"))

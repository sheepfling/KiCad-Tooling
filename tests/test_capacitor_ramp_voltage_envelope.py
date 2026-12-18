"""A voltage ramp must fit the explicitly reviewed polarity span."""

import pytest

from kicad_tooling.hwrepo.component_charging_models import CapacitorChargingEnvelope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def ramp_spec(change: float):
    spec = requirement(maximum_expected_voltage_v=12, rated_voltage_v=20)
    entry = spec.requirements[0].model_copy(
        update={
            "maximum_expected_reverse_voltage_v": 2,
            "allowable_reverse_voltage_v": 3,
            "reverse_voltage_basis": "Synthetic reverse rating",
            "charging_envelope": CapacitorChargingEnvelope(
                maximum_capacitance_f=0.001,
                voltage_change_v=change,
                minimum_ramp_s=1,
                concurrent_load_a=0,
                allowable_source_current_a=1,
                capacitance_basis="Synthetic capacitance",
                ramp_basis="Synthetic voltage ramp",
                source_current_basis="Synthetic source limit",
            ),
        }
    )
    return spec.model_copy(update={"requirements": (entry,)})


@pytest.mark.parametrize(("change", "expected"), ((14, "PASS"), (14.01, "FAIL")))
def test_ramp_voltage_span(change: float, expected: str) -> None:
    spec = ramp_spec(change)
    checks = component_voltage_rating_checks(spec, netlist())
    check = next(c for c in checks if c.id.endswith("/ramp-voltage-envelope"))
    assert check.status == expected
    missing = component_voltage_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert (
        next(c for c in missing if c.id.endswith("/ramp-voltage-envelope")).status
        == "NOT_APPLICABLE"
    )


def test_ramp_without_reverse_scope_does_not_assume_zero_reverse() -> None:
    spec = ramp_spec(14)
    entry = spec.requirements[0].model_copy(
        update={
            "maximum_expected_reverse_voltage_v": None,
            "allowable_reverse_voltage_v": None,
            "reverse_voltage_basis": None,
        }
    )
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert not any(c.id.endswith("/ramp-voltage-envelope") for c in checks)

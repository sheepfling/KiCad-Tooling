"""Check periodic thermal scope and peak-temperature boundaries."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_transient_thermal_models import ComponentPeriodicThermal
from tests.test_component_power_ratings import netlist
from tests.test_component_pulse_repetition import repetition_spec
from tests.test_component_transient_thermal import thermal

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("period", "impedance", "scope", "temperature"),
    ((0.02, 10, "PASS", "PASS"), (0.02, 11, "PASS", "FAIL"), (0.019, 10, "FAIL", "NOT_APPLICABLE")),
)
def test_periodic_thermal_bounds(period, impedance, scope, temperature):
    spec = repetition_spec(period)
    pulse = spec.requirements[0].pulse_budget
    assert pulse is not None
    spec = spec.model_copy(
        update={
            "requirements": (
                spec.requirements[0].model_copy(
                    update={
                        "pulse_budget": pulse.model_copy(
                            update={"minimum_repetition_period_s": period}
                        )
                    }
                ),
            )
        }
    )
    periodic = ComponentPeriodicThermal(
        minimum_valid_period_s=0.02,
        maximum_valid_duration_s=0.01,
        maximum_peak_impedance_c_per_w=impedance,
        basis="Synthetic periodic steady-state peak impedance",
    )
    entry = spec.requirements[0].model_copy(
        update={"transient_thermal": thermal().model_copy(update={"periodic": periodic})}
    )
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = component_power_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/transient-thermal-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/transient-thermal")).status == temperature
    checks = component_power_rating_checks(spec, netlist(fault="wrong-part-id"))
    assert next(c for c in checks if c.id.endswith("/transient-thermal")).status == "NOT_APPLICABLE"


def test_periodic_bound_requires_a_pulse_train_and_duration_coverage():
    from tests.test_component_power_ratings import requirement

    periodic = ComponentPeriodicThermal(
        minimum_valid_period_s=0.02,
        maximum_valid_duration_s=0.009,
        maximum_peak_impedance_c_per_w=10,
        basis="Synthetic periodic bound",
    )
    for spec in (requirement(), repetition_spec(0.02)):
        entry = spec.requirements[0].model_copy(
            update={"transient_thermal": thermal().model_copy(update={"periodic": periodic})}
        )
        checks = component_power_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), netlist()
        )
        assert next(c for c in checks if c.id.endswith("/transient-thermal-scope")).status == "FAIL"

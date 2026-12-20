"""Native nominal capacitance bounds for reviewed energy-storage calculations."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_effective_scope_models import CapacitorEffectiveScope
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_stored_energy import stored_energy_limit
from tests.test_component_hold_up import hold_up
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def scope() -> CapacitorEffectiveScope:
    return CapacitorEffectiveScope(
        tolerance_fraction=0.1,
        minimum_effective_factor=0.5,
        maximum_effective_factor=1,
        tolerance_basis="Synthetic ±10% nominal tolerance",
        effective_factor_basis="Synthetic bias and temperature characterization",
    )


def checks(*, minimum: float, maximum: float, fault: str | None = None):
    spec = requirement(maximum_expected_voltage_v=10)
    entry = spec.requirements[0].model_copy(
        update={
            "effective_capacitance_scope": scope(),
            "hold_up_envelope": hold_up(0.001).model_copy(
                update={"minimum_effective_capacitance_f": minimum}
            ),
            "stored_energy_limit": stored_energy_limit().model_copy(
                update={"maximum_effective_capacitance_f": maximum}
            ),
        }
    )
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist(fault=fault)
    )


@pytest.mark.parametrize(
    ("minimum", "maximum", "status", "failed"),
    (
        (4.5e-6, 11e-6, "PASS", "none"),
        (4.5001e-6, 11e-6, "FAIL", "hold-up"),
        (4.5e-6, 10.999e-6, "FAIL", "stored-energy"),
    ),
)
def test_native_nominal_tolerance_and_derating(minimum, maximum, status, failed) -> None:
    results = checks(minimum=minimum, maximum=maximum)
    check = next(item for item in results if item.id.endswith("/effective-capacitance-scope"))
    assert check.status == status
    assert failed in check.detail
    hold = next(item for item in results if item.id.endswith("/hold-up-duration"))
    energy = next(item for item in results if item.id.endswith("/stored-energy"))
    if status == "FAIL":
        assert hold.status == energy.status == "NOT_APPLICABLE"


def test_scope_requires_native_identity() -> None:
    results = checks(minimum=4.5e-6, maximum=11e-6, fault="wrong-part-id")
    assert (
        next(c for c in results if c.id.endswith("/effective-capacitance-scope")).status
        == "NOT_APPLICABLE"
    )


def test_scope_requires_calculation_and_ordered_factors() -> None:
    entry = requirement().requirements[0]
    with pytest.raises(ValidationError, match="requires a capacitor calculation"):
        type(entry).model_validate({**entry.model_dump(), "effective_capacitance_scope": scope()})
    with pytest.raises(ValidationError, match="factors must be ordered"):
        CapacitorEffectiveScope.model_validate(
            {**scope().model_dump(), "minimum_effective_factor": 2}
        )


def test_unparseable_native_value_fails() -> None:
    from kicad_tooling.hwrepo.capacitor_effective_scope import effective_capacitance_check

    observed = netlist()
    component = observed.components["C1"].model_copy(update={"value": "unknown"})
    observed = observed.model_copy(update={"components": {"C1": component}})
    entry = (
        requirement()
        .requirements[0]
        .model_copy(update={"effective_capacitance_scope": scope(), "hold_up_envelope": hold_up(1)})
    )
    result = effective_capacitance_check(entry, observed, "synthetic", True)
    assert result is not None and result.status == "FAIL"

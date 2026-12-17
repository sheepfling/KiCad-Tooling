"""Synthetic stored-energy limit controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_stored_energy_models import CapacitorStoredEnergyLimit
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def stored_energy_limit(allowance: float = 0.05) -> CapacitorStoredEnergyLimit:
    return CapacitorStoredEnergyLimit(
        maximum_effective_capacitance_f=0.001,
        maximum_internal_voltage_v=10,
        allowable_stored_energy_j=allowance,
        capacitance_basis="Synthetic maximum effective capacitance",
        voltage_basis="Synthetic maximum internal voltage",
        energy_limit_basis="Synthetic reviewed energy budget",
    )


def energy_check(limit: CapacitorStoredEnergyLimit, *, fault: str | None = None):
    spec = requirement(maximum_expected_voltage_v=10)
    entry = spec.requirements[0].model_copy(update={"stored_energy_limit": limit})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist(fault=fault)
    )
    return next(check for check in checks if check.id.endswith("/stored-energy"))


@pytest.mark.parametrize(("allowance", "status"), ((0.05, "PASS"), (0.0499, "FAIL")))
def test_energy_boundary(allowance: float, status: str) -> None:
    check = energy_check(stored_energy_limit(allowance))
    assert check.status == status
    assert check.observed == pytest.approx(0.05)
    assert check.unit == "J"


def test_energy_requires_matching_identity_and_capacitor():
    assert energy_check(stored_energy_limit(), fault="wrong-part-id").status == "NOT_APPLICABLE"
    entry = requirement().requirements[0]
    with pytest.raises(ValidationError, match="capacitor symbol"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "expected_symbol": "Device:R",
                "stored_energy_limit": stored_energy_limit(),
            }
        )


def test_energy_requires_positive_bounds_and_basis():
    limit = stored_energy_limit()
    for change in ({"maximum_effective_capacitance_f": 0}, {"energy_limit_basis": ""}):
        with pytest.raises(ValidationError):
            CapacitorStoredEnergyLimit.model_validate({**limit.model_dump(), **change})


def test_energy_voltage_must_cover_component_envelope() -> None:
    entry = requirement().requirements[0]
    with pytest.raises(ValidationError, match="below expected voltage"):
        type(entry).model_validate(
            {**entry.model_dump(), "stored_energy_limit": stored_energy_limit()}
        )
    validated = type(entry).model_validate(
        {
            **entry.model_dump(),
            "maximum_expected_voltage_v": 10,
            "stored_energy_limit": stored_energy_limit(),
        }
    )
    assert validated.stored_energy_limit is not None

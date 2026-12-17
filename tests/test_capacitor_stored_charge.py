"""Synthetic stored-charge limit controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_stored_charge_models import CapacitorStoredChargeLimit
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def charge_limit(allowance: float = 0.01) -> CapacitorStoredChargeLimit:
    return CapacitorStoredChargeLimit(
        maximum_effective_capacitance_f=0.001,
        maximum_internal_voltage_v=10,
        allowable_stored_charge_c=allowance,
        capacitance_basis="Synthetic maximum capacitance",
        voltage_basis="Synthetic maximum voltage",
        charge_limit_basis="Synthetic charge budget",
    )


def charge_check(limit: CapacitorStoredChargeLimit, fault: str | None = None):
    spec = requirement(maximum_expected_voltage_v=10)
    entry = spec.requirements[0].model_copy(update={"stored_charge_limit": limit})
    checks = component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist(fault=fault)
    )
    return next(check for check in checks if check.id.endswith("/stored-charge"))


@pytest.mark.parametrize(("allowance", "status"), ((0.01, "PASS"), (0.0099, "FAIL")))
def test_charge_boundary(allowance: float, status: str) -> None:
    check = charge_check(charge_limit(allowance))
    assert check.status == status
    assert check.observed == pytest.approx(0.01)
    assert check.unit == "C"


def test_charge_requires_identity_and_capacitor_symbol() -> None:
    assert charge_check(charge_limit(), "wrong-part-id").status == "NOT_APPLICABLE"
    entry = requirement().requirements[0]
    with pytest.raises(ValidationError, match="capacitor symbol"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "expected_symbol": "Device:R",
                "stored_charge_limit": charge_limit(),
            }
        )


def test_charge_requires_positive_bounds_and_basis() -> None:
    limit = charge_limit()
    for change in ({"maximum_effective_capacitance_f": 0}, {"charge_limit_basis": ""}):
        with pytest.raises(ValidationError):
            CapacitorStoredChargeLimit.model_validate({**limit.model_dump(), **change})


def test_charge_voltage_must_cover_component_envelope() -> None:
    entry = requirement().requirements[0]
    with pytest.raises(ValidationError, match="below expected voltage"):
        type(entry).model_validate({**entry.model_dump(), "stored_charge_limit": charge_limit()})
    validated = type(entry).model_validate(
        {
            **entry.model_dump(),
            "maximum_expected_voltage_v": 10,
            "stored_charge_limit": charge_limit(),
        }
    )
    assert validated.stored_charge_limit is not None

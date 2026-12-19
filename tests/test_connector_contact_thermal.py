"""Reviewed contact temperature bounds include ambient and resistive heating."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_contact_thermal import (
    ConnectorContactThermalLimit,
    connector_contact_thermal_check,
)
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def thermal_limit() -> ConnectorContactThermalLimit:
    return ConnectorContactThermalLimit(
        maximum_ambient_c=40,
        maximum_contact_temperature_c=60,
        thermal_resistance_c_per_w=50,
        basis="Synthetic installed contact thermal model",
    )


@pytest.mark.parametrize("current,expected", [(2, "PASS"), (2.01, "FAIL")])
def test_contact_temperature_boundary(current, expected):
    result = connector_contact_thermal_check(
        _limit(), thermal_limit(), current, "temperature", "J1.1", applicable=True
    )
    assert result.status == expected


def test_contact_temperature_requires_resistance_and_assignment():
    with pytest.raises(ValidationError, match="requires a reviewed resistance"):
        type(contact()).model_validate({**contact().model_dump(), "thermal_limit": thermal_limit()})
    item = contact().model_copy(update={"loss_limit": _limit(), "thermal_limit": thermal_limit()})
    rows = connector_contact_rating_checks(
        requirement(contacts=(item,)), netlist(fault="wrong-net")
    )
    assert next(row for row in rows if row.id.endswith("/temperature")).status == "NOT_APPLICABLE"


@pytest.mark.parametrize("ambient,expected", [(50, "PASS"), (49, "FAIL")])
def test_thermal_ambient_covers_reviewed_population(ambient, expected):
    from kicad_tooling.hwrepo.connector_contact_thermal import connector_thermal_ambient_coverage
    from tests.test_connector_loaded_contacts import population

    pop = population(((0, 50, 3),)).model_copy(update={"contact_ids": ("vbus-contact",)})
    limit = thermal_limit().model_copy(update={"maximum_ambient_c": ambient})
    result = connector_thermal_ambient_coverage(limit, (pop,), "vbus-contact", "ambient")
    assert result is not None and result.status == expected


def test_thermal_ambient_ignores_other_contacts():
    from kicad_tooling.hwrepo.connector_contact_thermal import connector_thermal_ambient_coverage
    from tests.test_connector_loaded_contacts import population

    assert (
        connector_thermal_ambient_coverage(
            thermal_limit(), (population(((0, 50, 3),)),), "unrelated", "ambient"
        )
        is None
    )


def test_thermal_temperature_rejects_below_absolute_zero():
    with pytest.raises(ValidationError):
        ConnectorContactThermalLimit.model_validate(
            {**thermal_limit().model_dump(), "maximum_ambient_c": -300}
        )


@pytest.mark.parametrize("ambient,expected", [(50, "PASS"), (49, "FAIL")])
def test_thermal_population_coverage_is_reported(ambient, expected):
    from tests.test_connector_loaded_contacts import population

    item = contact().model_copy(
        update={
            "loss_limit": _limit(),
            "thermal_limit": thermal_limit().model_copy(update={"maximum_ambient_c": ambient}),
        }
    )
    pop = population(((0, 50, 3),), count=1).model_copy(update={"contact_ids": (item.id,)})
    spec = requirement(contacts=(item,))
    entry = spec.requirements[0].model_copy(update={"loaded_contact_populations": (pop,)})
    spec = spec.model_copy(update={"requirements": (entry,)})
    checks = connector_contact_rating_checks(spec, netlist())
    assert (
        next(row for row in checks if row.id.endswith("/thermal-ambient-coverage")).status
        == expected
    )


@pytest.mark.parametrize("external,expected", [(0, "PASS"), (0.01, "FAIL")])
def test_external_heat_is_included(external, expected):
    limit = thermal_limit().model_copy(
        update={
            "maximum_external_heat_w": external,
            "external_heat_basis": "Synthetic neighbor heat",
        }
    )
    result = connector_contact_thermal_check(
        _limit(), limit, 2, "temperature", "J1.1", applicable=True
    )
    assert result.status == expected


@pytest.mark.parametrize(
    "change",
    [
        {"maximum_external_heat_w": 1},
        {"external_heat_basis": "Synthetic"},
        {"maximum_external_heat_w": -1, "external_heat_basis": "Synthetic"},
    ],
)
def test_external_heat_requires_nonnegative_bound_and_basis(change):
    with pytest.raises(ValidationError):
        ConnectorContactThermalLimit.model_validate({**thermal_limit().model_dump(), **change})


def test_thermal_includes_pulse_train_heating():
    from tests.test_connector_contact_pulse import pulse_limit
    from tests.test_connector_contact_repetition import repetition_limit

    limit = thermal_limit().model_copy(update={"maximum_contact_temperature_c": 50})
    steady = connector_contact_thermal_check(
        _limit(), limit, 1, "temperature", "J1.1", applicable=True
    )
    train = connector_contact_thermal_check(
        _limit(),
        limit,
        1,
        "temperature",
        "J1.1",
        applicable=True,
        pulse=pulse_limit(),
        repetition=repetition_limit(),
    )
    assert steady.status == "PASS"
    assert train.status == "FAIL"
    assert train.observed == 60


def test_thermal_requires_valid_pulse_train():
    from tests.test_connector_contact_pulse import pulse_limit
    from tests.test_connector_contact_repetition import repetition_limit

    result = connector_contact_thermal_check(
        _limit(),
        thermal_limit(),
        1,
        "temperature",
        "J1.1",
        applicable=True,
        pulse=pulse_limit(),
        repetition=repetition_limit().model_copy(update={"minimum_period_s": 0.001}),
    )
    assert result.status == "NOT_APPLICABLE"

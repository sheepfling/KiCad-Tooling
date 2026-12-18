"""Reviewed loaded-contact thermal limits and ambient coverage."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_loaded_contact_models import (
    ConnectorLoadedContactLimit,
    ConnectorLoadedContactPopulation,
)
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def population(
    bounds: tuple[tuple[float, float, float], ...] = ((0, 25, 1.1), (25, 50, 1.0)),
    *,
    count: int = 2,
):
    return ConnectorLoadedContactPopulation(
        id="operating",
        contact_ids=("vbus", "return")[:count],
        minimum_ambient_c=0,
        maximum_ambient_c=50,
        limits=tuple(
            ConnectorLoadedContactLimit(
                minimum_loaded_contacts=2,
                maximum_loaded_contacts=2,
                minimum_ambient_c=a,
                maximum_ambient_c=b,
                allowable_current_per_contact_a=c,
                basis="Synthetic rated thermal table",
            )
            for a, b, c in bounds
        ),
        population_basis="Synthetic simultaneous load",
    )


def configured(pop: ConnectorLoadedContactPopulation):
    spec = requirement(
        contacts=(
            contact(id="vbus"),
            contact(id="return", pin_number="2", expected_function="GND", expected_net="GND"),
        )
    )
    entry = spec.requirements[0].model_copy(update={"loaded_contact_populations": (pop,)})
    return spec.model_copy(update={"requirements": (entry,)})


@pytest.mark.parametrize(
    ("bounds", "expected"),
    [
        (((0, 25, 1.1), (25, 50, 1.0)), ("PASS", "PASS")),
        (((0, 24, 1.1), (25, 50, 1.0)), ("FAIL", "NOT_APPLICABLE")),
        (((0, 50, 1.1), (20, 30, 0.9)), ("PASS", "FAIL")),
    ],
)
def test_loaded_contact_limits(bounds, expected):
    checks = connector_contact_rating_checks(configured(population(bounds)), netlist())
    assert (
        tuple(
            c.status
            for c in checks
            if c.id.endswith(("/loaded-operating/coverage", "/loaded-operating/current"))
        )
        == expected
    )


def test_population_count_and_native_identity_are_required():
    spec = configured(population(count=1))
    checks = connector_contact_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/loaded-operating/coverage")).status == "FAIL"
    checks = connector_contact_rating_checks(configured(population()), netlist(fault="dnp"))
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/loaded-operating/" in c.id)


def test_invalid_bounds_and_unknown_contacts_are_rejected():
    with pytest.raises(ValidationError, match="ordered"):
        population(((50, 0, 1),))
    entry = configured(population()).requirements[0]
    bad = population().model_copy(update={"contact_ids": ("unknown",)})
    with pytest.raises(ValidationError, match="declared contact IDs"):
        type(entry).model_validate({**entry.model_dump(), "loaded_contact_populations": (bad,)})


def test_population_requires_all_loaded_contacts_and_utilization_margin():
    spec = configured(population())
    entry = spec.requirements[0]
    other = entry.contacts[1].model_copy(update={"maximum_expected_current_a": 1.0})
    incomplete = population(count=1)
    with pytest.raises(ValidationError, match="every contact with nonzero load"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "contacts": (entry.contacts[0], other),
                "loaded_contact_populations": (incomplete,),
            }
        )
    derated = population(((0, 50, 1.0),)).model_copy(update={"maximum_utilization_fraction": 0.9})
    checks = connector_contact_rating_checks(configured(derated), netlist())
    assert next(c for c in checks if c.id.endswith("/loaded-operating/current")).status == "FAIL"

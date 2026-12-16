"""Synthetic controls for reviewed connector current groups."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_ratings import contact, netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def group():
    return ConnectorContactGroupCurrentLimit(
        id="bank",
        contact_ids=("a", "b"),
        rated_total_current_a=3.0,
        allowable_total_current_a=2.0,
        maximum_utilization_fraction=0.8,
        rating_source="Synthetic bank rating",
        rating_conditions="Synthetic two loaded contacts",
        derating_basis="Synthetic assembly review",
        load_basis="Synthetic sum of independent maximum contact currents",
    )


@pytest.mark.parametrize("current,expected", ((0.8, "PASS"), (0.81, "FAIL")))
def test_group_limit_can_fail_with_individually_valid_contacts(current, expected):
    contacts = (
        contact(id="a", maximum_expected_current_a=0.8),
        contact(
            id="b",
            pin_number="2",
            expected_function="GND",
            expected_net="GND",
            maximum_expected_current_a=current,
        ),
    )
    spec = requirement(contacts=contacts)
    entry = spec.requirements[0].model_copy(update={"current_groups": (group(),)})
    checks = connector_contact_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert all(check.status == "PASS" for check in checks[:-1])
    assert checks[-1].id.endswith("/group-bank/utilization")
    assert checks[-1].status == expected


def test_group_requires_valid_contact_assignments():
    spec = requirement(
        contacts=(contact(id="a"), contact(id="b", pin_number="2", expected_net="WRONG"))
    )
    entry = spec.requirements[0].model_copy(update={"current_groups": (group(),)})
    checks = connector_contact_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist()
    )
    assert checks[-1].status == "NOT_APPLICABLE"


def test_group_rejects_unknown_and_duplicate_contacts():
    spec = requirement()
    entry = spec.requirements[0]
    with pytest.raises(ValidationError, match="declared contact IDs"):
        type(entry).model_validate({**entry.model_dump(), "current_groups": (group(),)})
    with pytest.raises(ValidationError, match="must be unique"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {**group().model_dump(), "contact_ids": ("a", "A")}
        )
    with pytest.raises(ValidationError, match="cannot exceed"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {**group().model_dump(), "allowable_total_current_a": 4}
        )

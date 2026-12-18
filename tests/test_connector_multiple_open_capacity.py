"""Check multiple-open capacity against independent loss combinations."""

from fractions import Fraction
from itertools import combinations, product

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from kicad_tooling.hwrepo.connector_single_open_capacity import worst_open_capacity
from tests.test_connector_contact_ratings import contact
from tests.test_connector_parallel_current import _requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def test_worst_loss_matches_exhaustive_combinations():
    for bounds in product((0.0, 0.4, 0.8), repeat=4):
        contacts = tuple(
            contact(id=f"c{i}", pin_number=str(i + 1), maximum_expected_current_a=bound)
            for i, bound in enumerate(bounds)
        )
        exact = tuple(Fraction(str(bound)) for bound in bounds)
        for count in (1, 2, 3):
            expected = min(
                sum((value for i, value in enumerate(exact) if i not in lost), Fraction(0))
                for lost in combinations(range(4), count)
            )
            capacity, lost = worst_open_capacity(contacts, count)
            assert capacity == expected
            assert len(lost) == count
            assert worst_open_capacity(tuple(reversed(contacts)), count) == (capacity, lost)


def test_multiple_open_screen_and_invalid_assignment():
    entry = _requirement(0.8)
    third = entry.contacts[0].model_copy(update={"id": "c", "pin_number": "3"})
    group = entry.current_groups[0].model_copy(
        update={"contact_ids": ("a", "b", "c"), "open_contact_capacity_loss_count": 2}
    )
    entry = type(entry).model_validate(
        {
            **entry.model_dump(),
            "native_pin_numbers": ("1", "2", "3"),
            "contacts": (*entry.contacts, third),
            "current_groups": (group,),
        }
    )
    assert contact_group_checks(entry, {"a", "b", "c"}, "test")[-1].status == "PASS"
    assert contact_group_checks(entry, {"a", "b"}, "test")[-1].status == "NOT_APPLICABLE"
    group = group.model_copy(update={"required_parallel_current_a": 0.81})
    entry = entry.model_copy(update={"current_groups": (group,)})
    assert contact_group_checks(entry, {"a", "b", "c"}, "test")[-1].status == "FAIL"


def test_multiple_open_count_must_leave_a_survivor():
    group = _requirement(1).current_groups[0]
    with pytest.raises(ValidationError, match="surviving contact"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {**group.model_dump(), "open_contact_capacity_loss_count": 2}
        )

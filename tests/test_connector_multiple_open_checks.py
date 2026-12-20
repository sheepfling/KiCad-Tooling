"""Verify reviewed multiple-open allocations and their validation boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from kicad_tooling.hwrepo.connector_current_allocation_models import ConnectorMultipleOpenScenario
from tests.test_connector_parallel_current import _requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def scenario(current=0.8):
    return ConnectorMultipleOpenScenario.model_validate(
        {
            "open_contact_ids": ("b", "a"),
            "required_current_a": 0.8,
            "load_shedding_basis": "Synthetic fault-state reduction",
            "basis": "Synthetic reviewed two-open state",
            "allocation": {
                "basis": "Synthetic measured allocation",
                "contacts": ({"contact_id": "c", "current_a": current},),
            },
        }
    )


@pytest.mark.parametrize(("current", "status"), ((0.8, "PASS"), (1.61, "FAIL")))
def test_multiple_open_allocation_requires_valid_assignments(current, status):
    entry = _requirement(1.4)
    third = entry.contacts[0].model_copy(update={"id": "c", "pin_number": "3"})
    group = ConnectorContactGroupCurrentLimit.model_validate(
        {
            **entry.current_groups[0].model_dump(),
            "contact_ids": ("a", "b", "c"),
            "multiple_open_scenarios": (scenario(current),),
        }
    )
    entry = type(entry).model_validate(
        {
            **entry.model_dump(),
            "native_pin_numbers": ("1", "2", "3"),
            "contacts": (*entry.contacts, third),
            "current_groups": (group,),
        }
    )
    checks = {c.id: c.status for c in contact_group_checks(entry, {"a", "b", "c"}, "test")}
    assert checks["test/group-bank/multiple-open-a+b"] == status
    assert checks["test/group-bank/multiple-open-a+b/group-utilization"] == "PASS"
    checks = {c.id: c.status for c in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/multiple-open-a+b"] == "NOT_APPLICABLE"


def test_multiple_open_rejects_duplicate_sets_and_unexplained_shedding():
    group = _requirement(1.4).current_groups[0]
    data = {**group.model_dump(), "contact_ids": ("a", "b", "c")}
    with pytest.raises(ValidationError, match="distinct loss sets"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {**data, "multiple_open_scenarios": (scenario(), scenario())}
        )
    with pytest.raises(ValidationError, match="load-shedding basis"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {
                **data,
                "multiple_open_scenarios": (
                    scenario().model_copy(update={"load_shedding_basis": None}),
                ),
            }
        )

"""Necessary capacity screens for single-open parallel connector contacts."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from tests.test_connector_parallel_current import _requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("demand", "status"), ((0.8, "PASS"), (0.80001, "FAIL")))
def test_worst_single_open_capacity(demand, status):
    entry = _requirement(demand)
    group = entry.current_groups[0].model_copy(update={"require_single_open_capacity": True})
    entry = entry.model_copy(update={"current_groups": (group,)})
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    check = checks["test/group-bank/single-open-capacity"]
    assert check.status == status
    assert "does not establish current sharing" in check.detail
    checks = {check.id: check for check in contact_group_checks(entry, {"a"}, "test")}
    assert checks["test/group-bank/single-open-capacity"].status == "NOT_APPLICABLE"


def test_capacity_requires_authored_demand():
    group = _requirement(1).current_groups[0]
    with pytest.raises(ValidationError, match="authored parallel demand"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {
                **group.model_dump(),
                "required_parallel_current_a": None,
                "parallel_current_basis": None,
                "require_single_open_capacity": True,
            }
        )


def test_worst_loss_uses_per_contact_bounds_and_is_order_independent():
    entry = _requirement(1.0)
    first, second = entry.contacts
    third = second.model_copy(
        update={"id": "c", "pin_number": "3", "maximum_expected_current_a": 4.0}
    )
    group = entry.current_groups[0].model_copy(
        update={"contact_ids": ("a", "b", "c"), "require_single_open_capacity": True}
    )
    entry = type(entry).model_validate(
        {
            **entry.model_dump(),
            "native_pin_numbers": ("1", "2", "3"),
            "contacts": (first, second, third),
            "current_groups": (group,),
        }
    )
    for ids in (("a", "b", "c"), ("c", "b", "a")):
        changed = entry.model_copy(
            update={"current_groups": (group.model_copy(update={"contact_ids": ids}),)}
        )
        check = contact_group_checks(changed, {"a", "b", "c"}, "test")[-1]
        assert check.status == "PASS"
        assert "1.6 A with c open" in check.detail

"""Synthetic operating-point allocation faults and controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from kicad_tooling.hwrepo.connector_current_allocation_models import ConnectorCurrentAllocation
from tests.test_connector_parallel_current import _requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def allocation(a: float, b: float) -> ConnectorCurrentAllocation:
    return ConnectorCurrentAllocation(
        basis="Synthetic simultaneous measured operating point",
        contacts=({"contact_id": "a", "current_a": a}, {"contact_id": "b", "current_a": b}),
    )


@pytest.mark.parametrize(
    ("a", "b", "status"),
    ((0.8, 0.6, "PASS"), (0.9, 0.5, "FAIL"), (0.7, 0.6, "FAIL")),
)
def test_allocation_checks_each_contact_and_exact_demand(a, b, status):
    entry = _requirement(1.4)
    group = entry.current_groups[0].model_copy(update={"parallel_allocation": allocation(a, b)})
    entry = entry.model_copy(update={"current_groups": (group,)})
    check = contact_group_checks(entry, {"a", "b"}, "synthetic")[-1]
    assert check.id.endswith("/parallel-allocation")
    assert check.status == status
    assert contact_group_checks(entry, {"a"}, "synthetic")[-1].status == "NOT_APPLICABLE"


def test_allocation_requires_exact_group_membership_and_demand():
    group = _requirement(1.4).current_groups[0]
    data = {**group.model_dump(), "parallel_allocation": allocation(0.7, 0.7).model_dump()}
    assert ConnectorContactGroupCurrentLimit.model_validate(data).parallel_allocation is not None
    data["contact_ids"] = ("a", "other")
    with pytest.raises(ValidationError, match="exactly the group contacts"):
        ConnectorContactGroupCurrentLimit.model_validate(data)
    data["contact_ids"] = ("a", "b")
    data["required_parallel_current_a"] = None
    data["parallel_current_basis"] = None
    with pytest.raises(ValidationError, match="requires an authored parallel demand"):
        ConnectorContactGroupCurrentLimit.model_validate(data)


def test_allocation_rejects_duplicate_contacts():
    with pytest.raises(ValidationError, match="must be unique"):
        ConnectorCurrentAllocation.model_validate(
            {
                "basis": "Synthetic",
                "contacts": (
                    {"contact_id": "a", "current_a": 1},
                    {"contact_id": "A", "current_a": 1},
                ),
            }
        )

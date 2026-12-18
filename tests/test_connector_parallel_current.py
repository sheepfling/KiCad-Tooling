"""Boundary tests for authored parallel-contact demand."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from tests.test_connector_contact_group_ratings import group
from tests.test_connector_contact_ratings import contact, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def _requirement(demand: float):
    contacts = (
        contact(id="a", maximum_expected_current_a=0.8),
        contact(id="b", pin_number="2", maximum_expected_current_a=0.8),
    )
    entry = requirement(contacts=contacts).requirements[0]
    parallel = group().model_copy(
        update={
            "required_parallel_current_a": demand,
            "parallel_current_basis": "Synthetic common-rail demand",
        }
    )
    return type(entry).model_validate({**entry.model_dump(), "current_groups": (parallel,)})


@pytest.mark.parametrize(("demand", "status"), ((1.6, "PASS"), (1.60001, "FAIL")))
def test_parallel_demand_respects_sum_of_contact_bounds(demand, status):
    entry = _requirement(demand)
    checks = contact_group_checks(entry, {"a", "b"}, "synthetic")
    assert (
        next(c for c in checks if c.id == "synthetic/group-bank/parallel-demand").status == status
    )
    withheld = contact_group_checks(entry, {"a"}, "synthetic")
    assert next(c for c in withheld if c.id.endswith("/parallel-demand")).status == "NOT_APPLICABLE"


def test_parallel_demand_requires_basis_and_common_net():
    with pytest.raises(ValidationError, match="supplied together"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {
                **group().model_dump(),
                "required_parallel_current_a": 1.0,
            }
        )
    entry = _requirement(1.0)
    changed = entry.contacts[1].model_copy(update={"expected_net": "OTHER"})
    with pytest.raises(ValidationError, match="share one exact net"):
        type(entry).model_validate({**entry.model_dump(), "contacts": (entry.contacts[0], changed)})

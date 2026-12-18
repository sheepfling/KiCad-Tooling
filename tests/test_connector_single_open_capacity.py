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

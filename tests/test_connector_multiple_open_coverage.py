"""Verify reviewed loss-set coverage independently of allocation outcomes."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from kicad_tooling.hwrepo.connector_multiple_open_coverage import multiple_open_coverage
from tests.test_connector_multiple_open_checks import scenario
from tests.test_connector_parallel_current import _requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def test_multiple_open_coverage_reports_missing_sets():
    group = (
        _requirement(1)
        .current_groups[0]
        .model_copy(
            update={
                "contact_ids": ("a", "b", "c"),
                "required_multiple_open_scenario_size": 2,
                "multiple_open_scenarios": (scenario(),),
            }
        )
    )
    check = multiple_open_coverage(group, "test")
    assert check is not None and check.status == "FAIL"
    assert "1 of 3" in check.detail and "a+c" in check.detail and "b+c" in check.detail
    scenarios = (scenario(),) + tuple(
        scenario().model_copy(update={"open_contact_ids": lost})
        for lost in (("a", "c"), ("b", "c"))
    )
    check = multiple_open_coverage(
        group.model_copy(update={"multiple_open_scenarios": scenarios}), "test"
    )
    assert check is not None and check.status == "PASS"


def test_required_loss_size_must_leave_a_survivor():
    group = _requirement(1).current_groups[0]
    with pytest.raises(ValidationError, match="surviving contact"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {**group.model_dump(), "required_multiple_open_scenario_size": 2}
        )

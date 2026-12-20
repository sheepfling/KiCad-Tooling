"""Synthetic single-open contact scenarios and invalid declarations."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactGroupCurrentLimit
from kicad_tooling.hwrepo.connector_current_allocation_models import ConnectorOpenContactScenario
from tests.test_connector_parallel_current import _requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def scenario(opened: str, survivor: str, current: float) -> ConnectorOpenContactScenario:
    return ConnectorOpenContactScenario.model_validate(
        {
            "open_contact_id": opened,
            "required_current_a": current,
            "basis": "Synthetic single-open operating requirement",
            "load_shedding_basis": "Synthetic reviewed fault-state load reduction",
            "allocation": {
                "basis": "Synthetic surviving-contact current evidence",
                "contacts": ({"contact_id": survivor, "current_a": current},),
            },
        }
    )


@pytest.mark.parametrize(("current", "status"), ((1.6, "PASS"), (1.61, "FAIL")))
def test_single_open_checks_surviving_contact(current, status):
    entry = _requirement(1.4)
    group = entry.current_groups[0].model_copy(
        update={"open_contact_scenarios": (scenario("a", "b", current), scenario("b", "a", 0.8))}
    )
    entry = entry.model_copy(update={"current_groups": (group,)})
    checks = {check.id: check.status for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/open-a"] == status
    assert checks["test/group-bank/open-b"] == "PASS"
    checks = {check.id: check.status for check in contact_group_checks(entry, {"a"}, "test")}
    assert checks["test/group-bank/open-a"] == "NOT_APPLICABLE"
    assert checks["test/group-bank/open-b"] == "NOT_APPLICABLE"


@pytest.mark.parametrize(
    "scenarios",
    (
        (scenario("a", "a", 0.8),),
        (scenario("unknown", "a", 0.8),),
        (scenario("a", "b", 0.8), scenario("A", "b", 0.8)),
    ),
)
def test_single_open_rejects_invalid_membership(scenarios):
    group = _requirement(1.4).current_groups[0]
    with pytest.raises(ValidationError, match="Open-contact"):
        ConnectorContactGroupCurrentLimit.model_validate(
            {**group.model_dump(), "open_contact_scenarios": scenarios}
        )


@pytest.mark.parametrize("complete,expected", ((False, "FAIL"), (True, "PASS")))
def test_required_single_open_coverage(complete, expected):
    entry = _requirement(1.4)
    scenarios = (scenario("a", "b", 0.8),)
    if complete:
        scenarios += (scenario("b", "a", 0.8),)
    group = entry.current_groups[0].model_copy(
        update={
            "require_all_single_open_scenarios": True,
            "open_contact_scenarios": scenarios,
        }
    )
    entry = entry.model_copy(update={"current_groups": (group,)})
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/single-open-coverage"].status == expected
    if not complete:
        assert "b" in checks["test/group-bank/single-open-coverage"].detail


def test_reduced_fault_demand_requires_shedding_basis():
    group = _requirement(1.4).current_groups[0]
    reduced = scenario("a", "b", 0.8).model_copy(update={"load_shedding_basis": None})
    data = {**group.model_dump(), "open_contact_scenarios": (reduced,)}
    with pytest.raises(ValidationError, match="load-shedding basis"):
        ConnectorContactGroupCurrentLimit.model_validate(data)
    data["open_contact_scenarios"] = (
        reduced.model_copy(update={"load_shedding_basis": "Synthetic load shed"}),
    )
    assert ConnectorContactGroupCurrentLimit.model_validate(data).open_contact_scenarios

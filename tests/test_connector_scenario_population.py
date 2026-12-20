"""Check loaded-contact thermal tables at reviewed scenario currents."""

import pytest

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from tests.test_connector_loaded_contacts import population
from tests.test_connector_open_contact_checks import scenario
from tests.test_connector_parallel_current import (
    _requirement,  # pyright: ignore[reportPrivateUsage]
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("current", "status"), ((1.0, "PASS"), (1.01, "FAIL")))
def test_open_contact_uses_surviving_count_and_current(current: float, status: str) -> None:
    entry = _requirement(current)
    pop = population(((0, 50, 1.0),)).model_copy(
        update={
            "contact_ids": ("a", "b"),
            "limits": (
                population(((0, 50, 1.0),))
                .limits[0]
                .model_copy(update={"minimum_loaded_contacts": 1, "maximum_loaded_contacts": 1}),
            ),
        }
    )
    group = entry.current_groups[0].model_copy(
        update={"open_contact_scenarios": (scenario("a", "b", current),)}
    )
    entry = entry.model_copy(
        update={"current_groups": (group,), "loaded_contact_populations": (pop,)}
    )
    checks = {check.id: check for check in contact_group_checks(entry, {"a", "b"}, "test")}
    assert checks["test/group-bank/open-a/loaded-operating/current"].status == status
    checks = {check.id: check for check in contact_group_checks(entry, {"a"}, "test")}
    assert "test/group-bank/open-a/loaded-operating/current" not in checks

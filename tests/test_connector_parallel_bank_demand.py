"""Parallel demand must also fit the reviewed bank rating."""

import pytest

from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
from tests.test_connector_parallel_current import (
    _requirement,  # pyright: ignore[reportPrivateUsage]
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("demand", "expected"), ((1.6, "PASS"), (1.60001, "FAIL")))
def test_parallel_bank_demand(demand: float, expected: str) -> None:
    entry = _requirement(demand)
    group = entry.current_groups[0].model_copy(update={"allowable_total_current_a": 1.5})
    entry = entry.model_copy(update={"current_groups": (group,)})
    checks = contact_group_checks(entry, {"a", "b"}, "synthetic")
    bank = next(c for c in checks if c.id.endswith("/parallel-bank-demand"))
    assert bank.status == "FAIL"
    group = group.model_copy(update={"allowable_total_current_a": 2})
    entry = entry.model_copy(update={"current_groups": (group,)})
    checks = contact_group_checks(entry, {"a", "b"}, "synthetic")
    assert next(c for c in checks if c.id.endswith("/parallel-bank-demand")).status == expected
    withheld = contact_group_checks(entry, {"a"}, "synthetic")
    assert (
        next(c for c in withheld if c.id.endswith("/parallel-bank-demand")).status
        == "NOT_APPLICABLE"
    )

"""Preserve exact net names in connector contact-count diagnostics."""

import pytest

from kicad_tooling.hwrepo.connector_supply_contact_count import (
    return_net_minimum_failures,
    supply_net_minimum_failures,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize(
    ("check", "role"),
    ((supply_net_minimum_failures, "Supply"), (return_net_minimum_failures, "Return")),
)
def test_contact_minimum_preserves_net_names(check, role: str) -> None:
    assignments = {"1": ("Supply net A",), "2": ("Supply net A",), "3": ("B", "C")}
    assert check(assignments, frozenset({"2"}), {"Supply net A": 2, "B": 1}) == (
        f"{role} net B has 0 connected contacts; requires 1",
        f"{role} net Supply net A has 1 connected contacts; requires 2",
    )

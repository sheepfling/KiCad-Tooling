"""Exact power contact evidence must agree with retained count inventories."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution import (
    scan_connector_return_distribution_map,
)
from kicad_tooling.hwrepo.connector_return_distribution_models import ConnectorReturnDistributionMap
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    distribution_map,
    observed_link,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize(
    ("role", "number", "net"),
    (("supply", "2", "NET_02"), ("return", "3", "NET_03")),
)
def test_required_power_evidence_agrees_with_count_inventory(
    role: str, number: str, net: str
) -> None:
    roles = ("signal", "supply", "return")
    observed = observed_link(roles)
    policy = {
        f"required_{role}_pin_nets": {number: net},
        "minimum_connected_supply_pins": 1,
        "minimum_supply_pins_by_net": {"NET_02": 1},
        "minimum_return_pins_by_net": {"NET_03": 1},
    }
    spec = distribution_map(minimum_signal_pin_count=1).requirements[0].model_copy(update=policy)
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = report.entries
    assert type(entry).model_validate(entry.model_dump()) == entry
    data = entry.model_dump()
    data[f"required_{role}_observed_nets"] = {number: ("OTHER",)}
    data[f"{role}_pin_net_mismatches"] = (
        f"J1.{number} (interface {number}) is on OTHER; expected {net}",
    )
    with pytest.raises(ValidationError, match=f"Required {role} evidence must match"):
        type(entry).model_validate(data)

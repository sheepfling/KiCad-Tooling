"""Project-scoped minimum connected connector supply contacts."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution import (
    scan_connector_return_distribution_map,
)
from kicad_tooling.hwrepo.connector_return_distribution_models import ConnectorReturnDistributionMap
from kicad_tooling.hwrepo.connector_supply_contact_count import qualifying_supply_contacts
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


def test_supply_count_excludes_open_ambiguous_and_wrong_net() -> None:
    assert qualifying_supply_contacts(
        {"1": ("VCC",), "2": ("VCC",), "3": (), "4": ("VCC", "ALT"), "5": ("ALT",)},
        frozenset({"2"}),
        ("VCC",),
    ) == ("1",)


@pytest.mark.parametrize(("minimum", "status"), ((2, "COMPLETE"), (3, "OUT_OF_RANGE")))
def test_supply_minimum_reaches_connector_review(minimum: int, status: str) -> None:
    roles = ("signal", "return", "supply", "supply")
    observed = observed_link(roles)
    base = distribution_map(minimum_signal_pin_count=1).requirements[0]
    spec = base.model_copy(update={"minimum_connected_supply_pins": minimum})
    scan = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = scan.entries
    assert entry.status == status
    assert set(entry.supply_observed_nets) == {"3", "4"}
    assert bool(entry.issues) == (status == "OUT_OF_RANGE")


def test_supply_net_scope_requires_positive_minimum() -> None:
    base = distribution_map().requirements[0]
    with pytest.raises(ValidationError, match="positive connected-supply minimum"):
        type(base).model_validate({**base.model_dump(), "allowed_supply_nets": ("VCC",)})


@pytest.mark.parametrize(("minimum", "status"), ((1, "BELOW_SCOPE"), (2, "OUT_OF_RANGE")))
def test_power_only_connector_obeys_supply_minimum(minimum: int, status: str) -> None:
    roles = ("supply", "return")
    observed = observed_link(roles)
    base = distribution_map(minimum_signal_pin_count=1).requirements[0]
    spec = base.model_copy(update={"minimum_connected_supply_pins": minimum})
    scan = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    assert scan.entries[0].status == status

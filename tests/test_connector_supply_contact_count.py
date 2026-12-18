"""Project-scoped minimum connected connector supply contacts."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution import (
    scan_connector_return_distribution_map,
)
from kicad_tooling.hwrepo.connector_return_distribution_models import ConnectorReturnDistributionMap
from kicad_tooling.hwrepo.connector_supply_contact_count import (
    qualifying_supply_contacts,
    qualifying_supply_count,
    supply_net_minimum_failures,
)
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


@pytest.mark.parametrize("common", (False, True))
def test_supply_minimum_can_require_one_net(common: bool) -> None:
    nets = {"1": ("V1",), "2": ("V2",), "3": ("V1",)}
    assert qualifying_supply_count(nets, frozenset(), ("V1", "V2"), common_net=common) == (
        2 if common else 3
    )
    roles = ("supply", "supply", "return")
    observed = observed_link(roles)
    spec = (
        distribution_map(minimum_signal_pin_count=1)
        .requirements[0]
        .model_copy(
            update={"minimum_connected_supply_pins": 2, "require_common_supply_net": common}
        )
    )
    scan = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    assert scan.entries[0].status == ("OUT_OF_RANGE" if common else "BELOW_SCOPE")


@pytest.mark.parametrize("missing", (False, True))
def test_independent_supply_rail_minima(missing: bool) -> None:
    roles = ("supply", "supply", "return")
    observed = observed_link(roles)
    spec = (
        distribution_map(minimum_signal_pin_count=1)
        .requirements[0]
        .model_copy(
            update={
                "minimum_supply_pins_by_net": {"NET_01": 1, "NET_02": 2 if missing else 1},
            }
        )
    )
    scan = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    assert scan.entries[0].status == ("OUT_OF_RANGE" if missing else "BELOW_SCOPE")
    assert bool(scan.entries[0].issues) == missing
    assert supply_net_minimum_failures({"1": ("NET_01",)}, frozenset({"1"}), {"NET_01": 1})

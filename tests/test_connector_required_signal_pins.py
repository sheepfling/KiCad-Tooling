"""Require exact native net assignments for reviewed connector signals."""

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


@pytest.mark.parametrize("expected", ("NET_01", "OTHER"))
@pytest.mark.parametrize("below_scope", (False, True))
def test_exact_signal_assignment(expected: str, below_scope: bool) -> None:
    roles = ("signal", "return")
    observed = observed_link(roles)
    spec = (
        distribution_map(minimum_signal_pin_count=2 if below_scope else 1)
        .requirements[0]
        .model_copy(update={"required_signal_pin_nets": {"1": expected}})
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = report.entries
    assert entry.status == (
        "OUT_OF_RANGE" if expected == "OTHER" else "BELOW_SCOPE" if below_scope else "COMPLETE"
    )
    assert entry.required_signal_observed_nets == {"1": ("NET_01",)}
    assert bool(entry.signal_pin_net_mismatches) == (expected == "OTHER")
    assert type(entry).model_validate(entry.model_dump()) == entry
    if expected == "OTHER":
        with pytest.raises(ValidationError, match="mismatches"):
            type(entry).model_validate({**entry.model_dump(), "signal_pin_net_mismatches": ()})


def test_signal_pin_policy_must_be_disjoint() -> None:
    base = distribution_map().requirements[0]
    with pytest.raises(ValidationError, match="disjoint"):
        type(base).model_validate(
            {
                **base.model_dump(),
                "required_signal_pin_nets": {"1": "A"},
                "required_supply_pin_nets": {"1": "B"},
            }
        )


def test_unclassified_contact_retains_reviewed_policy() -> None:
    roles = ("signal", "return", None)
    observed = observed_link(roles)
    spec = (
        distribution_map()
        .requirements[0]
        .model_copy(
            update={
                "required_signal_pin_nets": {"1": "NET_01"},
                "required_supply_pin_nets": {"3": "VCC"},
                "required_return_pin_nets": {"2": "GND"},
                "minimum_connected_supply_pins": 1,
                "allowed_supply_nets": ("VCC",),
                "require_common_supply_net": True,
                "minimum_supply_pins_by_net": {"VCC": 1},
                "minimum_return_pins_by_net": {"GND": 1},
                "minimum_signal_pins_by_net": {"NET_01": 1},
            }
        )
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = report.entries
    assert entry.status == "INCOMPLETE"
    for field in (
        "required_signal_pin_nets",
        "required_supply_pin_nets",
        "required_return_pin_nets",
        "minimum_connected_supply_pins",
        "allowed_supply_nets",
        "require_common_supply_net",
        "minimum_supply_pins_by_net",
        "minimum_return_pins_by_net",
        "minimum_signal_pins_by_net",
    ):
        assert getattr(entry, field) == getattr(spec, field)
    assert type(entry).model_validate(entry.model_dump()) == entry


def test_required_signal_evidence_cannot_disagree_with_count_inventory() -> None:
    roles = ("signal", "signal", "return")
    observed = observed_link(roles)
    spec = (
        distribution_map()
        .requirements[0]
        .model_copy(
            update={
                "required_signal_pin_nets": {"1": "NET_01"},
                "minimum_connected_signal_pins": 2,
            }
        )
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = report.entries
    assert entry.status == "BELOW_SCOPE"
    data = entry.model_dump()
    data["required_signal_observed_nets"] = {"1": ("OTHER",)}
    data["signal_pin_net_mismatches"] = ("J1.1 (interface 1) is on OTHER; expected NET_01",)
    with pytest.raises(ValidationError, match="match the signal contact inventory"):
        type(entry).model_validate(data)

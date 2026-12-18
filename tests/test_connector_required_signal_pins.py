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

"""Optional connected-contact denominator for connector return ratios."""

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


@pytest.mark.parametrize("connected_only", (False, True))
@pytest.mark.parametrize("open_return", (False, True))
def test_ratio_can_require_connected_returns(connected_only: bool, open_return: bool) -> None:
    roles = ("signal", "signal", "signal", "signal", "return", "return")
    observed = observed_link(roles)
    if open_return:
        observed = observed.model_copy(
            update={
                "nets": {net: pins for net, pins in observed.nets.items() if "J1.6" not in pins}
            }
        )
    spec = (
        distribution_map(minimum_signal_pin_count=1, maximum_signal_to_return_ratio=2)
        .requirements[0]
        .model_copy(update={"count_connected_returns_for_ratio": connected_only})
    )
    scan = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = scan.entries
    assert entry.status == ("OUT_OF_RANGE" if connected_only and open_return else "COMPLETE")
    assert entry.return_pin_count == 2
    assert entry.signal_to_return_ratio == (4 if connected_only and open_return else 2)
    assert len(entry.connected_return_pins) == (1 if open_return else 2)
    assert type(entry).model_validate(entry.model_dump()) == entry


def test_connected_ratio_rejects_forged_complete_evidence() -> None:
    roles = ("signal", "return", "return")
    observed = observed_link(roles)
    spec = (
        distribution_map(minimum_signal_pin_count=1)
        .requirements[0]
        .model_copy(update={"count_connected_returns_for_ratio": True})
    )
    scan = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    entry = scan.entries[0]
    with pytest.raises(ValidationError, match="Connected return pins"):
        type(entry).model_validate({**entry.model_dump(), "connected_return_pins": ("J1.2",)})

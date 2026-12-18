"""Check explicit connected signal minima against open and assigned contacts."""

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


@pytest.mark.parametrize("open_signal", (False, True))
@pytest.mark.parametrize("below_scope", (False, True))
def test_connected_signal_minimum(open_signal: bool, below_scope: bool) -> None:
    roles = ("signal", "signal", "return")
    observed = observed_link(roles)
    if open_signal:
        observed = observed.model_copy(
            update={
                "nets": {net: pins for net, pins in observed.nets.items() if "J1.2" not in pins}
            }
        )
    spec = (
        distribution_map(minimum_signal_pin_count=3 if below_scope else 1)
        .requirements[0]
        .model_copy(update={"minimum_connected_signal_pins": 2})
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = report.entries
    assert entry.status == (
        "OUT_OF_RANGE" if open_signal else "BELOW_SCOPE" if below_scope else "COMPLETE"
    )
    assert set(entry.signal_observed_nets) == {"1", "2"}
    assert bool(entry.issues) == open_signal
    assert type(entry).model_validate(entry.model_dump()) == entry
    if open_signal:
        with pytest.raises(ValidationError, match="Connected signal count"):
            type(entry).model_validate({**entry.model_dump(), "status": "COMPLETE"})


@pytest.mark.parametrize("missing", (False, True))
def test_independent_signal_net_minima(missing: bool) -> None:
    roles = ("signal", "signal", "return")
    observed = observed_link(roles)
    spec = (
        distribution_map(minimum_signal_pin_count=3)
        .requirements[0]
        .model_copy(
            update={"minimum_signal_pins_by_net": {"NET_01": 1, "NET_02": 2 if missing else 1}}
        )
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = report.entries
    assert entry.status == ("OUT_OF_RANGE" if missing else "BELOW_SCOPE")
    assert bool(entry.issues) == missing
    assert type(entry).model_validate(entry.model_dump()) == entry
    if missing:
        with pytest.raises(ValidationError, match="each reviewed net minimum"):
            type(entry).model_validate({**entry.model_dump(), "status": "COMPLETE"})

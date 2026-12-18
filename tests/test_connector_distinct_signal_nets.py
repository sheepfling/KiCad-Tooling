"""Review distinct signal nets independently of connected contact counts."""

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


@pytest.mark.parametrize("shared", (False, True))
def test_distinct_signal_minimum_below_scope(shared: bool) -> None:
    roles = ("signal", "signal", "return")
    observed = observed_link(roles)
    if shared:
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "NET_01": ("J1.1", "J1.2"), "NET_02": ()}}
        )
    spec = (
        distribution_map(minimum_signal_pin_count=3)
        .requirements[0]
        .model_copy(update={"minimum_distinct_signal_nets": 2})
    )
    report = scan_connector_return_distribution_map(
        ConnectorReturnDistributionMap(requirements=(spec,)),
        connector_coverage(roles, observed=observed),
        "e" * 64,
        observed,
    )
    (entry,) = report.entries
    assert entry.status == ("OUT_OF_RANGE" if shared else "BELOW_SCOPE")
    assert bool(entry.issues) == shared
    assert type(entry).model_validate(entry.model_dump()) == entry
    if shared:
        with pytest.raises(ValidationError, match="Distinct signal nets"):
            type(entry).model_validate({**entry.model_dump(), "status": "BELOW_SCOPE"})

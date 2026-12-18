"""Independent return domains require their own connected contacts."""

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


@pytest.mark.parametrize("missing", (False, True))
def test_independent_return_rail_minima(missing: bool) -> None:
    roles = ("return", "return", "supply")
    observed = observed_link(roles)
    spec = (
        distribution_map(minimum_signal_pin_count=1)
        .requirements[0]
        .model_copy(
            update={
                "minimum_return_pins_by_net": {"NET_01": 1, "NET_02": 2 if missing else 1},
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
    assert set(scan.entries[0].return_observed_nets) == {"1", "2"}


def test_return_minima_must_use_allowed_nets() -> None:
    base = distribution_map().requirements[0]
    with pytest.raises(ValidationError, match="Required return minima"):
        type(base).model_validate(
            {
                **base.model_dump(),
                "allowed_return_nets": ("RETURN",),
                "minimum_return_pins_by_net": {"OTHER": 1},
            }
        )

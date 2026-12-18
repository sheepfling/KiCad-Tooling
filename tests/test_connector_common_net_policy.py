"""Exact contact assignments must agree with authored common-net policy."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionRequirement,
)
from tests.design_lint_fixtures.connector_return_distribution import distribution_map

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("role", ["supply", "return"])
@pytest.mark.parametrize("shared", [False, True])
def test_exact_assignments_must_match_common_net_policy(role: str, shared: bool) -> None:
    base = distribution_map().requirements[0].model_dump()
    base.update(
        {
            f"minimum_connected_{role}_pins": 1,
            f"require_common_{role}_net": True,
            f"required_{role}_pin_nets": {
                "2": "RETURN_A",
                "3": "RETURN_A" if shared else "RETURN_B",
            },
        }
    )
    if shared:
        assert ConnectorReturnDistributionRequirement.model_validate(base) is not None
    else:
        with pytest.raises(ValidationError, match=f"Required {role} pins must share one net"):
            ConnectorReturnDistributionRequirement.model_validate(base)


@pytest.mark.parametrize("role", ["supply", "return"])
def test_per_net_minima_must_agree_with_common_net(role: str) -> None:
    base = distribution_map().requirements[0].model_dump()
    base.update(
        {
            f"minimum_connected_{role}_pins": 1,
            f"require_common_{role}_net": True,
            f"required_{role}_pin_nets": {"2": "NET_A"},
            f"minimum_{role}_pins_by_net": {"NET_B": 1},
        }
    )
    with pytest.raises(ValidationError, match=f"Required {role} net minima conflict"):
        ConnectorReturnDistributionRequirement.model_validate(base)

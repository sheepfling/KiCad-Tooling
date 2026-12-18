"""Shared connector evidence cannot omit reviewed expected peers on reload."""

from collections.abc import Callable

import pytest

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionEntry,
)
from kicad_tooling.hwrepo.connector_shared_return_evidence import validate_shared_return_evidence
from kicad_tooling.hwrepo.connector_shared_supply_evidence import validate_shared_supply_evidence
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from tests.design_lint_fixtures.connector_return_distribution import distribution_map
from tests.test_connector_return_distribution import lint_report

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize("role", ["return", "supply"])
def test_forged_expected_peer_is_rejected(role: str) -> None:
    report = lint_report(
        ("signal", "return"),
        policy=DesignLintPolicy(
            connector_return_distribution_map=distribution_map(
                minimum_signal_pin_count=1, maximum_signal_to_return_ratio=1
            )
        ),
    ).connector_return_distribution
    entry = report.entries[0]
    # Build a second retained peer with the same reviewed net membership.
    first = entry.model_copy(
        update={
            "require_shared_return_net": role == "return",
            "require_shared_supply_net": role == "supply",
            "expected_shared_connectors": ("J9",) if role == "return" else (),
            "expected_supply_connectors": ("J9",) if role == "supply" else (),
            "minimum_connected_return_pins": 1 if role == "return" else None,
            "minimum_connected_supply_pins": 1 if role == "supply" else None,
        }
    )
    second = first.model_copy(update={"connector_reference": "J2"})
    validate = (
        validate_shared_return_evidence if role == "return" else validate_shared_supply_evidence
    )
    with pytest.raises(ValueError, match=f"Shared {role} evidence must include every expected"):
        validate((first, second))


@pytest.mark.parametrize(
    "field,validate",
    [
        ("shared_return_nets", validate_shared_return_evidence),
        ("shared_supply_nets", validate_shared_supply_evidence),
    ],
)
def test_unrequested_shared_net_claim_is_rejected(
    field: str, validate: Callable[[tuple[ConnectorReturnDistributionEntry, ...]], None]
) -> None:
    report = lint_report(
        ("signal", "return"),
        policy=DesignLintPolicy(
            connector_return_distribution_map=distribution_map(
                minimum_signal_pin_count=1, maximum_signal_to_return_ratio=1
            )
        ),
    ).connector_return_distribution
    entry = report.entries[0].model_copy(update={field: ("FORGED",)})
    with pytest.raises(ValueError, match="requires a reviewed shared-"):
        validate((entry,))

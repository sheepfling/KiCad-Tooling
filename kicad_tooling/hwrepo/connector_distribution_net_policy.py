"""Reject contradictory reviewed connector common-net requirements."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .connector_return_distribution_models import ConnectorReturnDistributionRequirement


def validate_common_contact_nets(required: Mapping[str, str], *, common: bool, role: str) -> None:
    """A required common net cannot contain exact assignments to distinct nets."""
    if common and len(set(required.values())) > 1:
        raise ValueError(f"Required {role} pins must share one net under the common-net policy")


def validate_common_net_minima(
    minimums: Mapping[str, int], required: Mapping[str, str], *, common: bool, role: str
) -> None:
    """Distinct positive per-net minima cannot all belong to one common net."""
    if common and len(set(minimums) | set(required.values())) > 1:
        raise ValueError(f"Required {role} net minima conflict with the common-net policy")


def validate_distribution_common_nets(
    requirement: "ConnectorReturnDistributionRequirement",
) -> None:
    """Check supply and return policies independently."""
    validate_common_contact_nets(
        requirement.required_supply_pin_nets,
        common=requirement.require_common_supply_net,
        role="supply",
    )
    validate_common_contact_nets(
        requirement.required_return_pin_nets,
        common=requirement.require_common_return_net,
        role="return",
    )
    validate_common_net_minima(
        requirement.minimum_supply_pins_by_net,
        requirement.required_supply_pin_nets,
        common=requirement.require_common_supply_net,
        role="supply",
    )
    validate_common_net_minima(
        requirement.minimum_return_pins_by_net,
        requirement.required_return_pin_nets,
        common=requirement.require_common_return_net,
        role="return",
    )

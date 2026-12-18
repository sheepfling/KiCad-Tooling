"""Validate authored connector supply and return distribution policy."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .connector_distribution_net_policy import validate_distribution_common_nets
from .connector_shared_supply_policy import validate_shared_supply_policy

if TYPE_CHECKING:
    from .connector_return_distribution_models import ConnectorReturnDistributionRequirement


def validate_connector_distribution_policy(
    requirement: ConnectorReturnDistributionRequirement,
) -> None:
    """Reject conflicting or incomplete contact requirements."""
    validate_distribution_common_nets(requirement)
    signal = {pin.casefold() for pin in requirement.required_signal_pin_nets}
    other = {
        pin.casefold()
        for pin in (*requirement.required_supply_pin_nets, *requirement.required_return_pin_nets)
    }
    if len(signal) != len(requirement.required_signal_pin_nets) or signal & other:
        raise ValueError(
            "Required signal pins must be unique and disjoint from supply and return pins"
        )
    if requirement.allowed_return_nets and not set(requirement.minimum_return_pins_by_net) <= set(
        requirement.allowed_return_nets
    ):
        raise ValueError("Required return minima must use allowed return nets")
    if requirement.allowed_supply_nets and not set(requirement.minimum_supply_pins_by_net) <= set(
        requirement.allowed_supply_nets
    ):
        raise ValueError("Required supply minima must use allowed supply nets")
    if requirement.require_common_supply_net and not requirement.minimum_connected_supply_pins:
        raise ValueError("Common supply net review requires a positive connected-supply minimum")
    validate_shared_supply_policy(
        requirement.require_shared_supply_net,
        requirement.require_common_supply_net,
        requirement.shared_supply_group,
        requirement.expected_supply_connectors,
    )
    if len(set(requirement.allowed_supply_nets)) != len(requirement.allowed_supply_nets):
        raise ValueError("Allowed supply nets must be unique")
    if requirement.allowed_supply_nets and not requirement.minimum_connected_supply_pins:
        raise ValueError("Allowed supply nets require a positive connected-supply minimum")
    if requirement.allowed_supply_nets and any(
        net not in requirement.allowed_supply_nets
        for net in requirement.required_supply_pin_nets.values()
    ):
        raise ValueError("Required supply pin nets must be allowed supply nets")
    if len({pin.casefold() for pin in requirement.required_supply_pin_nets}) != len(
        requirement.required_supply_pin_nets
    ):
        raise ValueError("Required supply interface pins must be unique")
    if {pin.casefold() for pin in requirement.required_supply_pin_nets} & {
        pin.casefold() for pin in requirement.required_return_pin_nets
    }:
        raise ValueError("Required supply and return interface pins must be disjoint")
    if len({pin.casefold() for pin in requirement.required_return_pin_nets}) != len(
        requirement.required_return_pin_nets
    ):
        raise ValueError("Required return interface pins must be unique")
    if requirement.allowed_return_nets and any(
        net not in requirement.allowed_return_nets
        for net in requirement.required_return_pin_nets.values()
    ):
        raise ValueError("Required return pin nets must be allowed return nets")
    if len(set(requirement.allowed_return_nets)) != len(requirement.allowed_return_nets):
        raise ValueError("Allowed return nets must be unique")
    if requirement.require_common_return_net and not requirement.minimum_connected_return_pins:
        raise ValueError("Common return net review requires a positive connected-return minimum")
    if requirement.require_shared_return_net and not requirement.require_common_return_net:
        raise ValueError("Shared return net review requires common return net review")
    if (
        requirement.include_below_scope_in_shared_return
        and not requirement.require_shared_return_net
    ):
        raise ValueError("Below-scope shared return review requires shared return net review")
    if requirement.shared_return_group is not None and not requirement.require_shared_return_net:
        raise ValueError("A shared return group requires shared return net review")
    if requirement.expected_shared_connectors and not requirement.require_shared_return_net:
        raise ValueError("Expected shared connectors require shared return net review")
    if len({ref.casefold() for ref in requirement.expected_shared_connectors}) != len(
        requirement.expected_shared_connectors
    ):
        raise ValueError("Expected shared connectors must be unique")
    if requirement.allowed_return_nets and not requirement.minimum_connected_return_pins:
        raise ValueError("Allowed return nets require a positive connected-return minimum")

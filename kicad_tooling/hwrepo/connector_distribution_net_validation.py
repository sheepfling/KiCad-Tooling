"""Validate retained connector contact-count evidence."""

from typing import TYPE_CHECKING

from .connector_supply_contact_count import (
    qualifying_supply_count,
    return_net_minimum_failures,
    supply_net_minimum_failures,
)

if TYPE_CHECKING:
    from .connector_return_distribution_models import ConnectorReturnDistributionEntry


def distribution_net_minimum_failed(entry: "ConnectorReturnDistributionEntry") -> bool:
    """Return whether an explicitly reviewed contact minimum is unmet."""
    return bool(
        return_net_minimum_failures(
            entry.return_observed_nets,
            frozenset(entry.return_open_numbers),
            entry.minimum_return_pins_by_net,
        )
        or supply_net_minimum_failures(
            entry.supply_observed_nets,
            frozenset(entry.supply_open_numbers),
            entry.minimum_supply_pins_by_net,
        )
        or (
            entry.minimum_connected_supply_pins is not None
            and qualifying_supply_count(
                entry.supply_observed_nets,
                frozenset(entry.supply_open_numbers),
                entry.allowed_supply_nets,
                common_net=entry.require_common_supply_net,
            )
            < entry.minimum_connected_supply_pins
        )
    )


def validate_distribution_net_counts(entry: "ConnectorReturnDistributionEntry") -> None:
    """Check retained per-net minima and complete supply/return evidence."""
    if entry.status == "INCOMPLETE":
        return
    if entry.minimum_return_pins_by_net or entry.count_connected_returns_for_ratio:
        if set(entry.return_observed_nets) != set(entry.return_pin_map) or not set(
            entry.return_open_numbers
        ) <= set(entry.return_pin_map):
            raise ValueError("Return count evidence must cover the mapped return pins")
        if entry.status == "COMPLETE" and return_net_minimum_failures(
            entry.return_observed_nets,
            frozenset(entry.return_open_numbers),
            entry.minimum_return_pins_by_net,
        ):
            raise ValueError("Complete return coverage must meet each reviewed net minimum")
        if entry.count_connected_returns_for_ratio:
            connected = {
                entry.return_pin_map[number]
                for number, nets in entry.return_observed_nets.items()
                if len(nets) == 1 and number not in entry.return_open_numbers
            }
            if connected != set(entry.connected_return_pins):
                raise ValueError("Connected return pins must match observed net evidence")
    if entry.minimum_connected_supply_pins is None and not entry.minimum_supply_pins_by_net:
        return
    if set(entry.supply_observed_nets) != set(entry.supply_pin_map) or not set(
        entry.supply_open_numbers
    ) <= set(entry.supply_pin_map):
        raise ValueError("Supply count evidence must cover the mapped supply pins")
    if entry.status != "COMPLETE":
        return
    if supply_net_minimum_failures(
        entry.supply_observed_nets,
        frozenset(entry.supply_open_numbers),
        entry.minimum_supply_pins_by_net,
    ):
        raise ValueError("Complete supply coverage must meet each reviewed net minimum")
    count = qualifying_supply_count(
        entry.supply_observed_nets,
        frozenset(entry.supply_open_numbers),
        entry.allowed_supply_nets,
        common_net=entry.require_common_supply_net,
    )
    if (
        entry.minimum_connected_supply_pins is not None
        and count < entry.minimum_connected_supply_pins
    ):
        raise ValueError("Supply count must meet the connected-supply minimum")


def validate_required_power_contact_inventory(entry: "ConnectorReturnDistributionEntry") -> None:
    """Cross-check exact contact evidence against independently retained count inventories."""
    for role, observed, opened, required_observed, required_open in (
        (
            "return",
            entry.return_observed_nets,
            entry.return_open_numbers,
            entry.required_return_observed_nets,
            entry.required_return_open_pins,
        ),
        (
            "supply",
            entry.supply_observed_nets,
            entry.supply_open_numbers,
            entry.required_supply_observed_nets,
            entry.required_supply_open_pins,
        ),
    ):
        if not observed:
            continue
        if any(observed.get(number) != nets for number, nets in required_observed.items()) or (
            set(required_open) != set(opened) & required_observed.keys()
        ):
            raise ValueError(f"Required {role} evidence must match the contact count inventory")

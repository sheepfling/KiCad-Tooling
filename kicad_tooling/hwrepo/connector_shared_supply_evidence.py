"""Validate retained shared-supply evidence across connector report entries."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .connector_supply_contact_count import qualifying_supply_contacts

if TYPE_CHECKING:
    from .connector_return_distribution_models import ConnectorReturnDistributionEntry


def validate_shared_supply_evidence(entries: tuple[ConnectorReturnDistributionEntry, ...]) -> None:
    """Require shared net claims to follow from the retained group observations."""
    groups: dict[tuple[str, str], list[ConnectorReturnDistributionEntry]] = {}
    for entry in entries:
        if not entry.require_shared_supply_net:
            if (
                entry.shared_supply_nets
                or entry.supply_peer_connectors
                or entry.missing_supply_connectors
            ):
                raise ValueError("Shared supply evidence requires a reviewed shared-supply policy")
            continue
        key = (
            ("group", entry.shared_supply_group.casefold())
            if entry.shared_supply_group
            else ("interface", entry.interface_id.casefold())
        )
        groups.setdefault(key, []).append(entry)
    for group in groups.values():
        if any(entry.status == "INCOMPLETE" for entry in group):
            continue
        peers = tuple(
            sorted({entry.connector_reference for entry in group if entry.connector_reference})
        )
        if len(peers) < 2 or len(peers) != len(group):
            raise ValueError("Shared supply evidence requires distinct connector peers")
        expected = {ref.casefold() for entry in group for ref in entry.expected_supply_connectors}
        if not expected <= {ref.casefold() for ref in peers}:
            raise ValueError("Shared supply evidence must include every expected connector")
        qualifying: list[set[str]] = []
        for entry in group:
            minimum = entry.minimum_connected_supply_pins
            if not minimum:
                raise ValueError("Shared supply evidence requires a positive contact minimum")
            counts: dict[str, int] = {}
            for pin in qualifying_supply_contacts(
                entry.supply_observed_nets,
                frozenset(entry.supply_open_numbers),
                entry.allowed_supply_nets,
            ):
                net = entry.supply_observed_nets[pin][0]
                counts[net] = counts.get(net, 0) + 1
            qualifying.append({net for net, count in counts.items() if count >= minimum})
        common = tuple(sorted(qualifying[0].intersection(*qualifying[1:])))
        for entry in group:
            if entry.supply_peer_connectors != peers or entry.shared_supply_nets != common:
                raise ValueError("Shared supply evidence must match observed connector nets")
            if not common and entry.status != "OUT_OF_RANGE":
                raise ValueError("Split shared supply evidence must remain out of range")

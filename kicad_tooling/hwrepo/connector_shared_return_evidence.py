"""Validate shared-return claims against retained connector net memberships."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .connector_return_distribution_models import ConnectorReturnDistributionEntry


def validate_shared_return_evidence(entries: tuple[ConnectorReturnDistributionEntry, ...]) -> None:
    """Check complete groups without treating below-scope peers as required by default."""
    groups: dict[tuple[str, str], list[ConnectorReturnDistributionEntry]] = {}
    for entry in entries:
        if not entry.require_shared_return_net:
            if (
                entry.shared_return_nets
                or entry.return_peer_connectors
                or entry.missing_shared_connectors
            ):
                raise ValueError("Shared return evidence requires a reviewed shared-return policy")
            continue
        key = (
            ("group", entry.shared_return_group.casefold())
            if entry.shared_return_group
            else ("interface", entry.interface_id.casefold())
        )
        groups.setdefault(key, []).append(entry)
    for group in groups.values():
        if any(entry.status == "INCOMPLETE" for entry in group):
            continue
        participants = [
            entry
            for entry in group
            if entry.signal_pin_count >= entry.minimum_signal_pin_count
            or entry.include_below_scope_in_shared_return
        ]
        if not participants:
            continue
        peers = tuple(
            sorted(
                {entry.connector_reference for entry in participants if entry.connector_reference}
            )
        )
        if len(peers) < 2 or len(peers) != len(participants):
            raise ValueError("Shared return evidence requires distinct connector peers")
        expected = {ref.casefold() for entry in group for ref in entry.expected_shared_connectors}
        if not expected <= {ref.casefold() for ref in peers}:
            raise ValueError("Shared return evidence must include every expected connector")
        qualifying: list[set[str]] = []
        for entry in participants:
            minimum = entry.minimum_connected_return_pins
            if not minimum:
                raise ValueError("Shared return evidence requires a positive contact minimum")
            qualifying.append(
                {
                    net
                    for net, pins in entry.return_net_memberships.items()
                    if len(pins) >= minimum
                    and (not entry.allowed_return_nets or net in entry.allowed_return_nets)
                }
            )
        common = tuple(sorted(qualifying[0].intersection(*qualifying[1:])))
        for entry in participants:
            if entry.return_peer_connectors != peers or entry.shared_return_nets != common:
                raise ValueError("Shared return evidence must match observed connector nets")
            if not common and entry.status != "OUT_OF_RANGE":
                raise ValueError("Split shared return evidence must remain out of range")

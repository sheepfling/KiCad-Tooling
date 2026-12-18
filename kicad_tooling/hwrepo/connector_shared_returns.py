"""Compare authored shared-return groups across connector instances."""

from __future__ import annotations

from .connector_return_distribution_models import (
    ConnectorReturnDistributionEntry,
    ConnectorReturnDistributionRequirement,
)


def shared_returns(
    rows: list[tuple[ConnectorReturnDistributionRequirement, ConnectorReturnDistributionEntry]],
) -> tuple[ConnectorReturnDistributionEntry, ...]:
    """Compare explicitly grouped interfaces or instances of one interface."""
    groups: dict[tuple[str, str], list[int]] = {}
    for index, (requirement, entry) in enumerate(rows):
        # Exact pin mismatches can be reported even below the ratio's signal scope.
        # Keep incomplete mappings in the group so missing evidence cannot hide a peer.
        in_scope = (
            entry.status == "INCOMPLETE"
            or entry.signal_pin_count >= requirement.minimum_signal_pin_count
            or requirement.include_below_scope_in_shared_return
        )
        if requirement.require_shared_return_net and in_scope:
            key = (
                ("group", requirement.shared_return_group.casefold())
                if requirement.shared_return_group
                else ("interface", requirement.interface_id.casefold())
            )
            groups.setdefault(key, []).append(index)
    entries = [entry for _, entry in rows]
    for indices in groups.values():
        qualifying: list[set[str]] = []
        for index in indices:
            requirement, entry = rows[index]
            minimum = requirement.minimum_connected_return_pins
            assert minimum is not None and minimum > 0
            qualifying.append(
                {
                    net
                    for net, pins in entry.return_net_memberships.items()
                    if len(pins) >= minimum
                    and (
                        not requirement.allowed_return_nets
                        or net in requirement.allowed_return_nets
                    )
                }
            )
        common = qualifying[0].intersection(*qualifying[1:])
        peers = tuple(
            sorted({ref for i in indices if (ref := entries[i].connector_reference) is not None})
        )
        observed_refs = {ref.casefold() for ref in peers}
        expected = {
            ref
            for i in indices
            for ref in rows[i][0].expected_shared_connectors
            if ref.casefold() not in observed_refs
        }
        missing = tuple(sorted(expected))
        incomplete = (
            bool(missing)
            or len(indices) < 2
            or len(observed_refs) != len(indices)
            or any(entries[i].status == "INCOMPLETE" for i in indices)
        )
        for index in indices:
            entry = entries[index]
            entries[index] = entry.model_copy(
                update={
                    "status": (
                        "INCOMPLETE"
                        if incomplete
                        else "OUT_OF_RANGE"
                        if not common
                        else entry.status
                    ),
                    "shared_return_nets": tuple(sorted(common)) if not incomplete else (),
                    "return_peer_connectors": peers,
                    "missing_shared_connectors": missing,
                    "issues": (
                        *entry.issues,
                        (
                            "Shared return review requires all expected connectors and at least "
                            "two distinct complete in-scope connectors"
                        ),
                    )
                    if incomplete
                    else entry.issues,
                }
            )
    return tuple(entries)

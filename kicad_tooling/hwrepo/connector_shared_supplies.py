"""Compare explicitly grouped connector supply rails, including power-only ports."""

from __future__ import annotations

from .connector_return_distribution_models import (
    ConnectorReturnDistributionEntry,
    ConnectorReturnDistributionRequirement,
)
from .connector_supply_contact_count import qualifying_supply_contacts


def shared_supplies(
    rows: list[tuple[ConnectorReturnDistributionRequirement, ConnectorReturnDistributionEntry]],
    entries: tuple[ConnectorReturnDistributionEntry, ...],
) -> tuple[ConnectorReturnDistributionEntry, ...]:
    """Require a common eligible supply net across each authored connector group."""
    groups: dict[tuple[str, str], list[int]] = {}
    for index, (requirement, _) in enumerate(rows):
        if requirement.require_shared_supply_net:
            key = (
                ("group", requirement.shared_supply_group.casefold())
                if requirement.shared_supply_group
                else ("interface", requirement.interface_id.casefold())
            )
            groups.setdefault(key, []).append(index)
    result = list(entries)
    for indices in groups.values():
        peers = tuple(sorted({ref for i in indices if (ref := entries[i].connector_reference)}))
        observed = {ref.casefold() for ref in peers}
        missing = tuple(
            sorted(
                {
                    ref
                    for i in indices
                    for ref in rows[i][0].expected_supply_connectors
                    if ref.casefold() not in observed
                }
            )
        )
        incomplete = (
            bool(missing)
            or len(observed) < 2
            or len(observed) != len(indices)
            or any(entries[i].status == "INCOMPLETE" for i in indices)
        )
        qualifying: list[set[str]] = []
        for i in indices:
            requirement, entry = rows[i][0], entries[i]
            minimum = requirement.minimum_connected_supply_pins
            assert minimum is not None and minimum > 0
            eligible = qualifying_supply_contacts(
                entry.supply_observed_nets,
                frozenset(entry.supply_open_numbers),
                requirement.allowed_supply_nets,
            )
            counts: dict[str, int] = {}
            for pin in eligible:
                net = entry.supply_observed_nets[pin][0]
                counts[net] = counts.get(net, 0) + 1
            qualifying.append({net for net, count in counts.items() if count >= minimum})
        common = qualifying[0].intersection(*qualifying[1:])
        for i in indices:
            entry = result[i]
            status = entry.status
            if incomplete:
                status = "INCOMPLETE"
            elif not common:
                status = "OUT_OF_RANGE"
            elif status == "BELOW_SCOPE":
                # Shared supply review applies even without signal contacts.
                status = "OUT_OF_RANGE" if entry.return_pin_net_mismatches else status
            result[i] = entry.model_copy(
                update={
                    "status": status,
                    "shared_supply_nets": tuple(sorted(common)) if not incomplete else (),
                    "supply_peer_connectors": peers,
                    "missing_supply_connectors": missing,
                    "issues": (
                        *entry.issues,
                        "Shared supply review requires at least two distinct complete connectors and all expected members",
                    )
                    if incomplete
                    else entry.issues,
                }
            )
    return tuple(result)

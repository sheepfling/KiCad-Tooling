"""Project-scoped connector signal/return contact distribution review."""

from __future__ import annotations

from fractions import Fraction

from .connector_coverage_models import ConnectorCoverageEntry, ConnectorCoverageReport
from .connector_peer_pin_models import ConnectorPinRole
from .connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
    ConnectorReturnDistributionEntry,
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)


def _required_returns(signal_count: int, maximum_ratio: float) -> int:
    """Calculate the smallest integer return count that meets the authored ratio."""
    if signal_count == 0:
        return 0
    ratio = Fraction(str(maximum_ratio))
    return (signal_count * ratio.denominator + ratio.numerator - 1) // ratio.numerator


def _incomplete_entry(
    requirement: ConnectorReturnDistributionRequirement,
    connector: ConnectorCoverageEntry | None,
    issues: tuple[str, ...],
) -> ConnectorReturnDistributionEntry:
    return ConnectorReturnDistributionEntry(
        id=requirement.id,
        connector_reference=None if connector is None else connector.reference,
        interface_id=requirement.interface_id,
        status="INCOMPLETE",
        signal_pin_count=0,
        return_pin_count=0,
        required_return_pin_count=0,
        minimum_connected_return_pins=requirement.minimum_connected_return_pins,
        allowed_return_nets=requirement.allowed_return_nets,
        require_common_return_net=requirement.require_common_return_net,
        require_shared_return_net=requirement.require_shared_return_net,
        minimum_signal_pin_count=requirement.minimum_signal_pin_count,
        maximum_signal_to_return_ratio=requirement.maximum_signal_to_return_ratio,
        basis=requirement.basis,
        issues=issues,
    )


def _entry(
    requirement: ConnectorReturnDistributionRequirement,
    connector: ConnectorCoverageEntry,
) -> ConnectorReturnDistributionEntry:
    if connector.status != "COVERED":
        return _incomplete_entry(
            requirement,
            connector,
            (
                (
                    f"Connector pin review is {connector.status}; complete its interface mapping "
                    "before counting contact roles"
                ),
                *connector.issues,
            ),
        )

    role_maps: dict[ConnectorPinRole, dict[str, str]] = {
        "signal": {},
        "return": {},
        "supply": {},
        "shield": {},
        "other": {},
    }
    unclassified: dict[str, str] = {}
    connected_returns: list[str] = []
    matching_returns: list[str] = []
    returns_by_net: dict[str, list[str]] = {}
    for pin in connector.mapped_pins:
        if pin.role is None:
            unclassified[pin.interface_pin_number] = pin.component_pin
        else:
            role_maps[pin.role][pin.interface_pin_number] = pin.component_pin
            if pin.role == "return" and len(pin.nets) == 1 and pin.unconnected_reason is None:
                connected_returns.append(pin.component_pin)
                returns_by_net.setdefault(pin.nets[0], []).append(pin.component_pin)
                if (
                    not requirement.allowed_return_nets
                    or pin.nets[0] in requirement.allowed_return_nets
                ):
                    matching_returns.append(pin.component_pin)
    if unclassified:
        return ConnectorReturnDistributionEntry(
            id=requirement.id,
            connector_reference=connector.reference,
            interface_id=requirement.interface_id,
            status="INCOMPLETE",
            signal_pin_map=dict(sorted(role_maps["signal"].items())),
            return_pin_map=dict(sorted(role_maps["return"].items())),
            supply_pin_map=dict(sorted(role_maps["supply"].items())),
            shield_pin_map=dict(sorted(role_maps["shield"].items())),
            other_pin_map=dict(sorted(role_maps["other"].items())),
            unclassified_pin_map=dict(sorted(unclassified.items())),
            signal_pin_count=len(role_maps["signal"]),
            return_pin_count=len(role_maps["return"]),
            required_return_pin_count=0,
            minimum_connected_return_pins=requirement.minimum_connected_return_pins,
            allowed_return_nets=requirement.allowed_return_nets,
            require_common_return_net=requirement.require_common_return_net,
            require_shared_return_net=requirement.require_shared_return_net,
            minimum_signal_pin_count=requirement.minimum_signal_pin_count,
            maximum_signal_to_return_ratio=requirement.maximum_signal_to_return_ratio,
            basis=requirement.basis,
            issues=(
                (
                    "Interface catalog must assign signal, return, supply, shield, or other role "
                    "to every mapped pin used by this threshold"
                ),
            ),
        )

    signal_count = len(role_maps["signal"])
    return_count = len(role_maps["return"])
    required_count = (
        _required_returns(signal_count, requirement.maximum_signal_to_return_ratio)
        if signal_count >= requirement.minimum_signal_pin_count
        else 0
    )
    ratio = None if return_count == 0 else signal_count / return_count
    if signal_count < requirement.minimum_signal_pin_count:
        status = "BELOW_SCOPE"
    elif return_count < required_count or (
        requirement.minimum_connected_return_pins is not None
        and (
            max(
                (len(set(pins) & set(matching_returns)) for pins in returns_by_net.values()),
                default=0,
            )
            if requirement.require_common_return_net
            else len(matching_returns)
        )
        < requirement.minimum_connected_return_pins
    ):
        status = "OUT_OF_RANGE"
    else:
        status = "COMPLETE"
    return ConnectorReturnDistributionEntry(
        id=requirement.id,
        connector_reference=connector.reference,
        interface_id=requirement.interface_id,
        status=status,
        signal_pin_map=dict(sorted(role_maps["signal"].items())),
        return_pin_map=dict(sorted(role_maps["return"].items())),
        supply_pin_map=dict(sorted(role_maps["supply"].items())),
        shield_pin_map=dict(sorted(role_maps["shield"].items())),
        other_pin_map=dict(sorted(role_maps["other"].items())),
        signal_pin_count=signal_count,
        return_pin_count=return_count,
        required_return_pin_count=required_count,
        connected_return_pins=tuple(sorted(connected_returns)),
        require_common_return_net=requirement.require_common_return_net,
        require_shared_return_net=requirement.require_shared_return_net,
        return_net_memberships={
            net: tuple(sorted(pins)) for net, pins in sorted(returns_by_net.items())
        }
        if requirement.require_common_return_net
        else {},
        allowed_return_nets=requirement.allowed_return_nets,
        matching_return_pins=tuple(sorted(matching_returns))
        if requirement.allowed_return_nets
        else (),
        minimum_connected_return_pins=requirement.minimum_connected_return_pins,
        signal_to_return_ratio=ratio,
        minimum_signal_pin_count=requirement.minimum_signal_pin_count,
        maximum_signal_to_return_ratio=requirement.maximum_signal_to_return_ratio,
        basis=requirement.basis,
    )


def scan_connector_return_distribution_map(
    requirement_map: ConnectorReturnDistributionMap,
    connector_coverage: ConnectorCoverageReport | None,
    netlist_sha256: str | None,
) -> ConnectorReturnDistributionCoverageReport:
    """Compare authored ratios with explicitly mapped interface pin roles."""
    if connector_coverage is None:
        return ConnectorReturnDistributionCoverageReport(
            status="BLOCKED",
            issue="Source-bound connector interface coverage is unavailable for return-distribution review",
        )
    if netlist_sha256 is None:
        return ConnectorReturnDistributionCoverageReport(
            status="BLOCKED",
            issue="Source-bound native netlist hash is unavailable for return-distribution review",
        )
    if connector_coverage.interface_catalog_sha256 is None:
        return ConnectorReturnDistributionCoverageReport(
            status="BLOCKED",
            netlist_sha256=netlist_sha256,
            issue="Hash-bound interface catalog is unavailable for role-based contact review",
        )

    entries: list[ConnectorReturnDistributionEntry] = []
    for requirement in requirement_map.requirements:
        matching = tuple(
            item
            for item in connector_coverage.entries
            if item.interface_id is not None
            and item.interface_id.casefold() == requirement.interface_id.casefold()
        )
        if not matching:
            entries.append(
                _incomplete_entry(
                    requirement,
                    None,
                    (f"No reviewed connector is bound to interface {requirement.interface_id}",),
                )
            )
            continue
        group = tuple(_entry(requirement, connector) for connector in matching)
        entries.extend(_shared_returns(requirement, group))

    return ConnectorReturnDistributionCoverageReport(
        status="INCOMPLETE" if any(item.status == "INCOMPLETE" for item in entries) else "COMPLETE",
        netlist_sha256=netlist_sha256,
        interface_catalog_sha256=connector_coverage.interface_catalog_sha256,
        entries=tuple(entries),
    )


def _shared_returns(
    requirement: ConnectorReturnDistributionRequirement,
    entries: tuple[ConnectorReturnDistributionEntry, ...],
) -> tuple[ConnectorReturnDistributionEntry, ...]:
    """Require a qualifying net shared by every in-scope instance of this interface."""
    if not requirement.require_shared_return_net:
        return entries
    active = tuple(entry for entry in entries if entry.status != "BELOW_SCOPE")
    if not active:
        return entries
    minimum = requirement.minimum_connected_return_pins
    assert minimum is not None and minimum > 0
    qualifying = [
        {
            net
            for net, pins in entry.return_net_memberships.items()
            if len(pins) >= minimum
            and (not requirement.allowed_return_nets or net in requirement.allowed_return_nets)
        }
        for entry in active
    ]
    common = qualifying[0].intersection(*qualifying[1:])
    incomplete = len(active) < 2 or any(entry.status == "INCOMPLETE" for entry in active)
    peers = tuple(
        sorted(entry.connector_reference for entry in active if entry.connector_reference)
    )
    return tuple(
        entry.model_copy(
            update={
                "status": (
                    "INCOMPLETE" if incomplete else "OUT_OF_RANGE" if not common else entry.status
                ),
                "shared_return_nets": tuple(sorted(common)) if not incomplete else (),
                "return_peer_connectors": peers,
                "issues": (
                    *entry.issues,
                    "Shared return review requires at least two complete in-scope connectors",
                )
                if incomplete
                else entry.issues,
            }
        )
        if entry.status != "BELOW_SCOPE"
        else entry
        for entry in entries
    )

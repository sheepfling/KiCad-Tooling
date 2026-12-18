"""Project-scoped connector signal/return contact distribution review."""

from __future__ import annotations

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageEntry, ConnectorCoverageReport
from .connector_peer_pin_models import ConnectorPinRole
from .connector_required_contact_nets import required_contact_net_mismatches
from .connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
    ConnectorReturnDistributionEntry,
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from .connector_return_ratio import (
    connected_return_minimum_failed,
    required_return_contacts,
    return_ratio_count,
    signal_to_return_ratio,
)
from .connector_shared_returns import shared_returns
from .connector_shared_supplies import shared_supplies
from .connector_signal_contact_count import (
    connected_signal_count,
    distinct_signal_net_minimum_failure,
    signal_net_minimum_failures,
)
from .connector_supply_contact_count import (
    qualifying_supply_count,
    return_net_minimum_failures,
    supply_net_minimum_failures,
)
from .netlist_contract_models import NetlistContract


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
        required_return_pin_nets=requirement.required_return_pin_nets,
        required_supply_pin_nets=requirement.required_supply_pin_nets,
        required_signal_pin_nets=requirement.required_signal_pin_nets,
        minimum_connected_supply_pins=requirement.minimum_connected_supply_pins,
        allowed_supply_nets=requirement.allowed_supply_nets,
        require_common_supply_net=requirement.require_common_supply_net,
        minimum_supply_pins_by_net=requirement.minimum_supply_pins_by_net,
        minimum_return_pins_by_net=requirement.minimum_return_pins_by_net,
        require_common_return_net=requirement.require_common_return_net,
        require_shared_supply_net=requirement.require_shared_supply_net,
        shared_supply_group=requirement.shared_supply_group,
        expected_supply_connectors=requirement.expected_supply_connectors,
        require_shared_return_net=requirement.require_shared_return_net,
        include_below_scope_in_shared_return=requirement.include_below_scope_in_shared_return,
        shared_return_group=requirement.shared_return_group,
        expected_shared_connectors=requirement.expected_shared_connectors,
        minimum_signal_pin_count=requirement.minimum_signal_pin_count,
        minimum_distinct_signal_nets=requirement.minimum_distinct_signal_nets,
        minimum_connected_signal_pins=requirement.minimum_connected_signal_pins,
        minimum_signal_pins_by_net=requirement.minimum_signal_pins_by_net,
        maximum_signal_to_return_ratio=requirement.maximum_signal_to_return_ratio,
        count_connected_returns_for_ratio=requirement.count_connected_returns_for_ratio,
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
            required_return_pin_nets=requirement.required_return_pin_nets,
            required_supply_pin_nets=requirement.required_supply_pin_nets,
            required_signal_pin_nets=requirement.required_signal_pin_nets,
            minimum_connected_supply_pins=requirement.minimum_connected_supply_pins,
            allowed_supply_nets=requirement.allowed_supply_nets,
            require_common_supply_net=requirement.require_common_supply_net,
            minimum_supply_pins_by_net=requirement.minimum_supply_pins_by_net,
            minimum_return_pins_by_net=requirement.minimum_return_pins_by_net,
            require_common_return_net=requirement.require_common_return_net,
            require_shared_supply_net=requirement.require_shared_supply_net,
            shared_supply_group=requirement.shared_supply_group,
            expected_supply_connectors=requirement.expected_supply_connectors,
            require_shared_return_net=requirement.require_shared_return_net,
            include_below_scope_in_shared_return=requirement.include_below_scope_in_shared_return,
            shared_return_group=requirement.shared_return_group,
            expected_shared_connectors=requirement.expected_shared_connectors,
            minimum_signal_pin_count=requirement.minimum_signal_pin_count,
            minimum_distinct_signal_nets=requirement.minimum_distinct_signal_nets,
            minimum_connected_signal_pins=requirement.minimum_connected_signal_pins,
            minimum_signal_pins_by_net=requirement.minimum_signal_pins_by_net,
            maximum_signal_to_return_ratio=requirement.maximum_signal_to_return_ratio,
            count_connected_returns_for_ratio=requirement.count_connected_returns_for_ratio,
            basis=requirement.basis,
            issues=(
                (
                    "Interface catalog must assign signal, return, supply, shield, or other role "
                    "to every mapped pin used by this threshold"
                ),
            ),
        )

    by_number = {pin.interface_pin_number: pin for pin in connector.mapped_pins}
    observed_required: dict[str, tuple[str, ...]] = {}
    open_required: set[str] = set()
    observed_supply: dict[str, tuple[str, ...]] = {}
    open_supply: set[str] = set()
    observed_signal: dict[str, tuple[str, ...]] = {}
    open_signal: set[str] = set()
    missing_roles: list[str] = []
    for role, required, observed_pins, open_pins in (
        ("return", requirement.required_return_pin_nets, observed_required, open_required),
        ("supply", requirement.required_supply_pin_nets, observed_supply, open_supply),
        ("signal", requirement.required_signal_pin_nets, observed_signal, open_signal),
    ):
        for number in sorted(required):
            pin = by_number.get(number)
            if pin is None or pin.role != role:
                missing_roles.append(
                    f"Required {role} interface pin {number} is absent or not a {role}"
                )
            else:
                observed_pins[number] = pin.nets
                if pin.unconnected_reason is not None:
                    open_pins.add(number)
    if missing_roles:
        return _incomplete_entry(requirement, connector, tuple(missing_roles))

    pin_mismatches = required_contact_net_mismatches(
        requirement.required_return_pin_nets,
        role_maps["return"],
        observed_required,
        frozenset(open_required),
    )
    supply_mismatches = required_contact_net_mismatches(
        requirement.required_supply_pin_nets,
        role_maps["supply"],
        observed_supply,
        frozenset(open_supply),
    )
    signal_mismatches = required_contact_net_mismatches(
        requirement.required_signal_pin_nets,
        role_maps["signal"],
        observed_signal,
        frozenset(open_signal),
    )
    signal_count = len(role_maps["signal"])
    signal_nets = {
        pin.interface_pin_number: pin.nets for pin in connector.mapped_pins if pin.role == "signal"
    }
    signal_open = frozenset(
        pin.interface_pin_number
        for pin in connector.mapped_pins
        if pin.role == "signal" and pin.unconnected_reason is not None
    )
    signal_minimum = requirement.minimum_connected_signal_pins
    signal_issues = (
        (
            f"Connected signal contacts {connected_signal_count(signal_nets, signal_open)} are below the reviewed minimum {signal_minimum}",
        )
        if signal_minimum is not None
        and connected_signal_count(signal_nets, signal_open) < signal_minimum
        else ()
    )
    distinct_issue = distinct_signal_net_minimum_failure(
        signal_nets, signal_open, requirement.minimum_distinct_signal_nets
    )
    if distinct_issue:
        signal_issues += (distinct_issue,)
    signal_issues += signal_net_minimum_failures(
        signal_nets, signal_open, requirement.minimum_signal_pins_by_net
    )
    supply_nets = {
        pin.interface_pin_number: pin.nets for pin in connector.mapped_pins if pin.role == "supply"
    }
    supply_open = frozenset(
        pin.interface_pin_number
        for pin in connector.mapped_pins
        if pin.role == "supply" and pin.unconnected_reason is not None
    )
    supply_count = qualifying_supply_count(
        supply_nets,
        supply_open,
        requirement.allowed_supply_nets,
        common_net=requirement.require_common_supply_net,
    )
    supply_issues = (
        (
            (
                f"Connected eligible supply contacts {supply_count} are below the reviewed minimum "
                f"{requirement.minimum_connected_supply_pins}"
            ),
        )
        if requirement.minimum_connected_supply_pins is not None
        and supply_count < requirement.minimum_connected_supply_pins
        else ()
    )
    supply_issues += supply_net_minimum_failures(
        supply_nets, supply_open, requirement.minimum_supply_pins_by_net
    )
    return_nets = {
        pin.interface_pin_number: pin.nets for pin in connector.mapped_pins if pin.role == "return"
    }
    return_open = frozenset(
        pin.interface_pin_number
        for pin in connector.mapped_pins
        if pin.role == "return" and pin.unconnected_reason is not None
    )
    return_issues = return_net_minimum_failures(
        return_nets, return_open, requirement.minimum_return_pins_by_net
    )
    return_count = len(role_maps["return"])
    required_count = (
        required_return_contacts(signal_count, requirement.maximum_signal_to_return_ratio)
        if signal_count >= requirement.minimum_signal_pin_count
        else 0
    )
    ratio_count = return_ratio_count(
        return_count, len(connected_returns), requirement.count_connected_returns_for_ratio
    )
    ratio = signal_to_return_ratio(signal_count, ratio_count)
    if (
        pin_mismatches
        or supply_mismatches
        or signal_mismatches
        or supply_issues
        or return_issues
        or signal_issues
    ):
        status = "OUT_OF_RANGE"
    elif signal_count < requirement.minimum_signal_pin_count:
        status = "BELOW_SCOPE"
    elif ratio_count < required_count or connected_return_minimum_failed(
        requirement.minimum_connected_return_pins,
        len(matching_returns),
        tuple((net, tuple(pins)) for net, pins in returns_by_net.items()),
        requirement.allowed_return_nets,
        requirement.require_common_return_net,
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
        minimum_distinct_signal_nets=requirement.minimum_distinct_signal_nets,
        minimum_connected_signal_pins=signal_minimum,
        minimum_signal_pins_by_net=requirement.minimum_signal_pins_by_net,
        signal_observed_nets=signal_nets
        if signal_minimum is not None
        or requirement.minimum_distinct_signal_nets is not None
        or requirement.minimum_signal_pins_by_net
        else {},
        signal_open_numbers=tuple(sorted(signal_open))
        if signal_minimum is not None
        or requirement.minimum_distinct_signal_nets is not None
        or requirement.minimum_signal_pins_by_net
        else (),
        return_pin_count=return_count,
        count_connected_returns_for_ratio=requirement.count_connected_returns_for_ratio,
        required_return_pin_count=required_count,
        connected_return_pins=tuple(sorted(connected_returns)),
        required_return_pin_nets=requirement.required_return_pin_nets,
        required_supply_pin_nets=requirement.required_supply_pin_nets,
        required_signal_pin_nets=requirement.required_signal_pin_nets,
        required_signal_observed_nets=observed_signal,
        required_signal_open_pins=tuple(sorted(open_signal)),
        signal_pin_net_mismatches=signal_mismatches,
        minimum_connected_supply_pins=requirement.minimum_connected_supply_pins,
        allowed_supply_nets=requirement.allowed_supply_nets,
        require_common_supply_net=requirement.require_common_supply_net,
        minimum_supply_pins_by_net=requirement.minimum_supply_pins_by_net,
        minimum_return_pins_by_net=requirement.minimum_return_pins_by_net,
        return_observed_nets=return_nets
        if requirement.minimum_return_pins_by_net or requirement.count_connected_returns_for_ratio
        else {},
        return_open_numbers=tuple(sorted(return_open))
        if requirement.minimum_return_pins_by_net or requirement.count_connected_returns_for_ratio
        else (),
        supply_observed_nets=supply_nets
        if requirement.minimum_connected_supply_pins is not None
        or requirement.minimum_supply_pins_by_net
        else {},
        supply_open_numbers=tuple(sorted(supply_open))
        if requirement.minimum_connected_supply_pins is not None
        or requirement.minimum_supply_pins_by_net
        else (),
        required_supply_observed_nets=observed_supply,
        required_supply_open_pins=tuple(sorted(open_supply)),
        supply_pin_net_mismatches=supply_mismatches,
        required_return_observed_nets=observed_required,
        required_return_open_pins=tuple(sorted(open_required)),
        return_pin_net_mismatches=pin_mismatches,
        require_common_return_net=requirement.require_common_return_net,
        require_shared_supply_net=requirement.require_shared_supply_net,
        shared_supply_group=requirement.shared_supply_group,
        expected_supply_connectors=requirement.expected_supply_connectors,
        require_shared_return_net=requirement.require_shared_return_net,
        include_below_scope_in_shared_return=requirement.include_below_scope_in_shared_return,
        shared_return_group=requirement.shared_return_group,
        expected_shared_connectors=requirement.expected_shared_connectors,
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
        issues=supply_issues + return_issues + signal_issues,
    )


def scan_connector_return_distribution_map(
    requirement_map: ConnectorReturnDistributionMap,
    connector_coverage: ConnectorCoverageReport | None,
    netlist_sha256: str | None,
    observed: NetlistContract,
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

    dnp = {ref.casefold() for ref in observed.dnp_components}
    current = source_matched_connector_pin_evidence(observed, connector_coverage)
    rows: list[tuple[ConnectorReturnDistributionRequirement, ConnectorReturnDistributionEntry]] = []
    for requirement in requirement_map.requirements:
        matching = tuple(
            item
            for item in connector_coverage.entries
            if item.interface_id is not None
            and item.interface_id.casefold() == requirement.interface_id.casefold()
        )
        if not matching:
            rows.append(
                (
                    requirement,
                    _incomplete_entry(
                        requirement,
                        None,
                        (
                            f"No reviewed connector is bound to interface {requirement.interface_id}",
                        ),
                    ),
                )
            )
            continue
        for connector in matching:
            entry = (
                _incomplete_entry(
                    requirement,
                    connector,
                    ("A required connector is marked DNP in the native netlist",),
                )
                if connector.reference.casefold() in dnp
                else _incomplete_entry(
                    requirement,
                    connector,
                    ("Connector mapping does not match the current native netlist",),
                )
                if connector.status == "COVERED"
                and (
                    not connector.mapped_pins
                    or any(current.get(pin.component_pin) != pin for pin in connector.mapped_pins)
                )
                else _entry(requirement, connector)
            )
            rows.append((requirement, entry))
    entries = shared_supplies(rows, shared_returns(rows))

    return ConnectorReturnDistributionCoverageReport(
        status="INCOMPLETE" if any(item.status == "INCOMPLETE" for item in entries) else "COMPLETE",
        netlist_sha256=netlist_sha256,
        interface_catalog_sha256=connector_coverage.interface_catalog_sha256,
        entries=entries,
    )

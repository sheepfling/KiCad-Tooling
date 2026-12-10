"""Capture and replay source rows for connector PART_ID peer coverage."""

from __future__ import annotations

from .connector_comparison_scope_types import ConnectorComparisonScope
from .connector_part_id_peer_report_models import (
    ConnectorPartIdPeerPinCandidateMemberSource,
    ConnectorPartIdPeerPinCandidatePinSource,
)
from .connector_part_id_peer_report_models import (
    ConnectorPartIdPeerPinCandidateSource as ReportCandidateSource,
)
from .connector_peer_pin_scan import (
    ConnectorPartIdPeerPinCandidateSource,
    ConnectorPartIdPeerPinScan,
    scan_connector_part_id_peer_pins,
)
from .netlist_contract_models import ComponentContract, NetlistContract


def capture_connector_part_id_peer_candidate_sources(
    sources: tuple[ConnectorPartIdPeerPinCandidateSource, ...],
) -> tuple[ReportCandidateSource, ...]:
    """Convert the scanner's selected inputs into stable serialized source rows."""
    return tuple(
        ReportCandidateSource(
            part_id=source.part_id,
            members=tuple(
                ConnectorPartIdPeerPinCandidateMemberSource(
                    reference=member.reference,
                    part_id=member.part_id,
                    value=member.value,
                    footprint=member.footprint,
                    symbol=member.symbol,
                    pin_numbers=member.pin_numbers,
                    observed_pin_numbers=member.observed_pin_numbers,
                    pins=tuple(
                        ConnectorPartIdPeerPinCandidatePinSource(
                            number=pin.number,
                            function=pin.function,
                            electrical_type=pin.electrical_type,
                            assignments=pin.assignments,
                        )
                        for pin in member.pins
                    ),
                    peer_assignment_group=member.peer_assignment_group,
                    peer_assignment_basis=member.peer_assignment_basis,
                )
                for member in source.members
            ),
        )
        for source in sources
    )


def replay_connector_part_id_peer_scan(
    sources: tuple[ReportCandidateSource, ...],
) -> ConnectorPartIdPeerPinScan:
    """Rebuild the live scanner input from saved typed facts and run its canonical scan."""
    components: dict[str, ComponentContract] = {}
    symbols: dict[str, str] = {}
    pin_numbers: dict[str, tuple[str, ...]] = {}
    pin_functions: dict[str, str] = {}
    pin_electrical_types: dict[str, str] = {}
    nets_by_name: dict[str, set[str]] = {}
    unconnected_pin_rows: dict[str, tuple[str, ...]] = {}
    scopes: dict[str, ConnectorComparisonScope] = {}
    declared_references: list[str] = []

    for group_index, source in enumerate(sources):
        for member in source.members:
            reference = member.reference
            reference_key = reference.casefold()
            declared_references.append(reference)
            components[reference] = ComponentContract(
                value=member.value,
                footprint=member.footprint,
                part_id=member.part_id,
            )
            symbols[reference] = member.symbol
            pin_numbers[reference] = member.pin_numbers
            if member.peer_assignment_group is not None:
                basis = member.peer_assignment_basis
                if basis is None:
                    raise ValueError("Reviewed PART_ID peer scope is missing its basis")
                scopes[reference] = ConnectorComparisonScope(
                    group=member.peer_assignment_group,
                    basis=basis,
                )
            for pin in member.pins:
                native_pin = f"{reference}.{pin.number}"
                if pin.function is not None:
                    pin_functions[native_pin] = pin.function
                if pin.electrical_type is not None:
                    pin_electrical_types[native_pin] = pin.electrical_type
                for net in pin.assignments:
                    nets_by_name.setdefault(net, set()).add(native_pin)
            if member.observed_pin_numbers:
                unconnected_pin_rows[f"source-observed-{group_index}-{reference_key}"] = tuple(
                    f"{reference}.{number}" for number in member.observed_pin_numbers
                )

    observed = NetlistContract(
        components=components,
        nets={net: tuple(pins) for net, pins in nets_by_name.items()},
        unconnected_nets=unconnected_pin_rows,
        component_symbols=symbols,
        pin_functions=pin_functions,
        pin_electrical_types=pin_electrical_types,
        component_pin_numbers=pin_numbers,
    )
    return scan_connector_part_id_peer_pins(
        observed,
        tuple(declared_references),
        scopes,
    )

"""Build immutable generic all-open rows for one footprint-peer scan scope."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinAllOpen


def generic_all_open_peer_records(
    assignments_by_pin: Sequence[tuple[str, Mapping[str, tuple[str, ...]]]],
    *,
    footprint: str,
    value: str,
    pin_functions: Mapping[str, str],
    owner_reference: str,
    symbols: tuple[str, ...],
    common_anchor_pin_numbers: tuple[str, ...],
    peer_assignment_group: str | None,
    peer_assignment_basis: tuple[str, ...],
) -> tuple[ConnectorFootprintPeerPinAllOpen, ...]:
    """Create deterministically ordered all-open records for one peer scope."""
    return tuple(
        ConnectorFootprintPeerPinAllOpen(
            footprint=footprint,
            value=value,
            pin_number=pin_number,
            pin_function=pin_functions[f"{owner_reference}.{pin_number}".casefold()],
            assignments=dict(sorted(assignments.items())),
            symbols=symbols,
            common_anchor_pin_numbers=common_anchor_pin_numbers,
            peer_assignment_group=peer_assignment_group,
            peer_assignment_basis=peer_assignment_basis,
        )
        for pin_number, assignments in assignments_by_pin
    )

"""Validate versioned footprint outline evidence for the PCB body heuristic."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def validate_footprint_outline_contract(
    snapshot: PcbConnectivitySnapshot,
    schema_version: int,
) -> None:
    """Require unique, footprint-bound outline evidence in native schema v16+."""
    if schema_version < 16:
        if snapshot.footprint_outlines:
            raise ValueError("Footprint outline observations require native PCB schema v16+")
        return
    if "footprint_outlines" not in snapshot.model_fields_set:
        raise ValueError("Native PCB schema v16 requires explicit footprint outline evidence")
    footprints = {item.reference.casefold() for item in snapshot.footprints}
    identities = [(item.reference.casefold(), item.source) for item in snapshot.footprint_outlines]
    if len(set(identities)) != len(identities):
        raise ValueError("Native PCB evidence contains duplicate footprint outline identities")
    if any(item.reference.casefold() not in footprints for item in snapshot.footprint_outlines):
        raise ValueError("Native PCB footprint outline refers to an absent footprint")

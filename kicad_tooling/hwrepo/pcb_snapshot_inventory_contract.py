"""Validate versioned native PCB inventory fields."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def validate_snapshot_inventory_contract(
    snapshot: PcbConnectivitySnapshot, schema_version: int
) -> None:
    if schema_version >= 4:
        if "access_probe_observations" not in snapshot.model_fields_set:
            raise ValueError("Native PCB schema v4+ requires explicit probe observations")
        if "access_probe_requests_sha256" not in snapshot.model_fields_set:
            raise ValueError("Native PCB schema v4+ requires explicit probe request evidence")
        if bool(snapshot.access_probe_observations) != (
            snapshot.access_probe_requests_sha256 is not None
        ):
            raise ValueError("Native PCB probe observations need matching request evidence")
    if any(item.physical_count is None for item in snapshot.pads) and any(
        item.physical_count is not None for item in snapshot.pads
    ):
        raise ValueError("Native PCB physical pad counts must cover the entire inventory")
    if schema_version >= 5 and any(
        "positions_nm" not in item.model_fields_set or not item.positions_nm
        for item in snapshot.pads
    ):
        raise ValueError("Native PCB schema v5+ requires physical pad-center positions")
    if schema_version >= 6 and "tracks" not in snapshot.model_fields_set:
        raise ValueError(
            f"Native PCB schema v{snapshot.schema_version} requires an explicit track inventory"
        )
    if schema_version >= 7:
        if "copper_layers" not in snapshot.model_fields_set or len(snapshot.copper_layers) < 2:
            raise ValueError(
                f"Native PCB schema v{snapshot.schema_version} requires the actual copper stack inventory"
            )
        if len({item.casefold() for item in snapshot.copper_layers}) != len(snapshot.copper_layers):
            raise ValueError("Native PCB copper stack contains duplicate layer names")

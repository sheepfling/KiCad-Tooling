"""Validate layer-specific via widths in native PCB snapshots."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def validate_via_layer_widths(snapshot: PcbConnectivitySnapshot, schema_version: int) -> None:
    if schema_version < 18:
        return
    stack = snapshot.copper_layers
    for via in snapshot.vias:
        if not via.layer_widths or via.start_layer not in stack or via.end_layer not in stack:
            raise ValueError(
                "Native PCB schema v18 requires via widths and a matching copper stack"
            )
        first, last = sorted((stack.index(via.start_layer), stack.index(via.end_layer)))
        if tuple(item.layer for item in via.layer_widths) != stack[first : last + 1]:
            raise ValueError("Native via layer widths must cover the complete ordered span")
        if via.layer_widths[0].diameter_nm != via.diameter_nm:
            raise ValueError("Native via top diameter differs from its layer width")

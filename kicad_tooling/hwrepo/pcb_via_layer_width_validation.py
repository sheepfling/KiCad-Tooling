"""Validate layer-specific via widths in native PCB snapshots."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .pcb_copper_stack_models import validate_copper_stack

if TYPE_CHECKING:
    from .pcb_connectivity_snapshot import PcbConnectivitySnapshot


def validate_via_layer_widths(snapshot: PcbConnectivitySnapshot, schema_version: int) -> None:
    if schema_version < 18:
        return
    stack = snapshot.copper_layers
    validate_copper_stack(stack)
    for via in snapshot.vias:
        if not via.layer_widths or via.start_layer not in stack or via.end_layer not in stack:
            raise ValueError(
                "Native PCB schema v18 requires via widths and a matching copper stack"
            )
        first, last = sorted((stack.index(via.start_layer), stack.index(via.end_layer)))
        outer_count = int(first == 0) + int(last == len(stack) - 1)
        if (
            via.kind == "through"
            and outer_count != 2
            or via.kind == "blind"
            and outer_count != 1
            or via.kind == "buried"
            and outer_count != 0
        ):
            raise ValueError("Native via kind conflicts with its copper layer span")
        if tuple(item.layer for item in via.layer_widths) != stack[first : last + 1]:
            raise ValueError("Native via layer widths must cover the complete ordered span")
        if via.layer_widths[0].diameter_nm != via.diameter_nm:
            raise ValueError("Native via top diameter differs from its layer width")

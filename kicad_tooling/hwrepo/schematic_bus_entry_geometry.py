"""Review bus-entry endpoints against source bus segments and wire endpoints."""

from dataclasses import dataclass
from math import dist

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_primitives import point_to_segment
from .schematic_geometry_source import (
    schematic_at,
    schematic_nodes,
    schematic_number,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import SchematicWireGeometryResult, wire_geometry


@dataclass(frozen=True, slots=True)
class BusEntryAttachment:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    entry_uuid: str
    start: tuple[float, float]
    end: tuple[float, float]
    bus_contact: bool
    wire_contact: bool


def unattached_bus_entries(tree: VerifiedSchematicSourceTree) -> tuple[BusEntryAttachment, ...]:
    """Require one endpoint on a bus and the other at a wire endpoint, in either order."""
    findings: list[BusEntryAttachment] = []
    digest = source_tree_sha256(tree.source_hashes)
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = document.text, document.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic version for bus entries")
        buses = wire_geometry(text, root, kind="bus")
        wires = wire_geometry(text, root)
        if buses.unsupported_reasons or wires.unsupported_reasons:
            raise ValueError("Unsupported bus or wire geometry")
        for entry in schematic_nodes(text, root, "bus_entry"):
            x, y, _ = schematic_at(text, entry, angle_required=False)
            sizes = schematic_nodes(text, entry, "size")
            atoms = sexpr_atoms(text, sizes[0]) if len(sizes) == 1 else ()
            uuid = schematic_scalar(text, entry, "uuid")
            if len(atoms) != 3 or not uuid:
                raise ValueError("Bus entry requires a unique size and UUID")
            end = (
                x + schematic_number(atoms[1], "bus entry width"),
                y + schematic_number(atoms[2], "bus entry height"),
            )
            start = (x, y)
            if dist(start, end) <= POINT_TOLERANCE_MM:
                raise ValueError("Degenerate bus entry")

            if (_on_bus(start, buses) and _on_wire(end, wires)) or (
                _on_bus(end, buses) and _on_wire(start, wires)
            ):
                continue
            findings.append(
                BusEntryAttachment(
                    binding.source_path,
                    binding.source_sha256,
                    digest,
                    binding.sheet_instance_path,
                    uuid,
                    start,
                    end,
                    _on_bus(start, buses) or _on_bus(end, buses),
                    _on_wire(start, wires) or _on_wire(end, wires),
                )
            )
    return tuple(sorted(findings, key=lambda item: (item.instance_path, item.entry_uuid)))


def _on_bus(point: tuple[float, float], buses: SchematicWireGeometryResult) -> bool:
    return any(
        (measurement := point_to_segment(point, segment.start, segment.end)) is not None
        and measurement[0] <= POINT_TOLERANCE_MM
        for segment in buses.wire_segments
    )


def _on_wire(point: tuple[float, float], wires: SchematicWireGeometryResult) -> bool:
    return any(dist(point, endpoint.point) <= POINT_TOLERANCE_MM for endpoint in wires.wire_ends)

"""Review no-connect markers without a source contact or wire attachment."""

from dataclasses import dataclass
from math import dist

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_primitives import point_to_segment
from .schematic_geometry_source import (
    schematic_at,
    schematic_library_symbols,
    schematic_nodes,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings
from .schematic_symbol_geometry import pins_for_instance
from .schematic_wire_geometry import label_anchors, wire_geometry


@dataclass(frozen=True, slots=True)
class OrphanNoConnect:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    uuid: str
    point: tuple[float, float]


def orphan_no_connects(tree: VerifiedSchematicSourceTree) -> tuple[OrphanNoConnect, ...]:
    """Find markers away from placed pin tips, sheet pins, wires and labels."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[OrphanNoConnect] = []
    for binding in schematic_instance_bindings(tree):
        doc = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = doc.text, doc.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for no-connect review")
        markers = schematic_nodes(text, root, "no_connect")
        if not markers:
            continue
        libraries = schematic_library_symbols(text, root)
        contacts: list[tuple[float, float]] = []
        for symbol in schematic_nodes(text, root, "symbol"):
            pins, issue = pins_for_instance(text, symbol, libraries, include_virtual_symbols=True)
            if issue:
                raise ValueError(f"Unsupported symbol pin geometry: {issue}")
            contacts.extend(pin.tip for pin in pins)
        for sheet in schematic_nodes(text, root, "sheet"):
            for pin in schematic_nodes(text, sheet, "pin"):
                x, y, _ = schematic_at(text, pin, angle_required=True)
                contacts.append((x, y))
        labels = label_anchors(text, root)
        wires = wire_geometry(text, root)
        buses = wire_geometry(text, root, kind="bus")
        if labels.unsupported_reasons or wires.unsupported_reasons or buses.unsupported_reasons:
            raise ValueError("Unsupported schematic contact geometry")
        contacts.extend(label.point for label in labels.labels)
        segments = (*wires.wire_segments, *buses.wire_segments)
        seen: set[str] = set()
        for marker in markers:
            nodes = schematic_nodes(text, marker, "uuid")
            atoms = sexpr_atoms(text, nodes[0]) if len(nodes) == 1 else ()
            if len(atoms) != 2 or not atoms[1] or atoms[1] in seen:
                raise ValueError("No-connect markers require distinct UUIDs")
            seen.add(atoms[1])
            x, y, _ = schematic_at(text, marker, angle_required=False)
            point = (x, y)
            if any(dist(point, contact) <= POINT_TOLERANCE_MM for contact in contacts):
                continue
            if any(
                (measurement := point_to_segment(point, segment.start, segment.end)) is not None
                and measurement[0] <= POINT_TOLERANCE_MM
                for segment in segments
            ):
                continue
            findings.append(
                OrphanNoConnect(
                    binding.source_path,
                    binding.source_sha256,
                    digest,
                    binding.sheet_instance_path,
                    atoms[1],
                    point,
                )
            )
    return tuple(sorted(findings, key=lambda item: (item.instance_path, item.uuid)))

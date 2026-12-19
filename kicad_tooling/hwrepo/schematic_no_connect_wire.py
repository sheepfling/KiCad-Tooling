"""Review no-connect markers placed on wire geometry."""

from dataclasses import dataclass
from math import dist

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_primitives import point_to_segment
from .schematic_geometry_source import (
    schematic_at,
    schematic_nodes,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import wire_geometry


@dataclass(frozen=True, slots=True)
class NoConnectWireContact:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    marker_uuid: str
    marker: tuple[float, float]
    wire_uuids: tuple[str, ...]


def no_connect_wire_contacts(tree: VerifiedSchematicSourceTree) -> tuple[NoConnectWireContact, ...]:
    """Find markers on wire segments or endpoints, including unsplit interiors."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[NoConnectWireContact] = []
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = document.text, document.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for no-connect review")
        wires = wire_geometry(text, root)
        if wires.unsupported_reasons:
            raise ValueError("Unsupported wire geometry")
        for marker in schematic_nodes(text, root, "no_connect"):
            x, y, _ = schematic_at(text, marker, angle_required=False)
            uuid_nodes = schematic_nodes(text, marker, "uuid")
            atoms = sexpr_atoms(text, uuid_nodes[0]) if len(uuid_nodes) == 1 else ()
            if len(atoms) != 2 or not atoms[1]:
                raise ValueError("No-connect marker requires a unique UUID")
            point = (x, y)
            contacts = {
                segment.uuid
                for segment in wires.wire_segments
                if (measurement := point_to_segment(point, segment.start, segment.end)) is not None
                and measurement[0] <= POINT_TOLERANCE_MM
            }
            contacts.update(
                endpoint.uuid
                for endpoint in wires.wire_ends
                if dist(point, endpoint.point) <= POINT_TOLERANCE_MM
            )
            if contacts:
                findings.append(
                    NoConnectWireContact(
                        binding.source_path,
                        binding.source_sha256,
                        digest,
                        binding.sheet_instance_path,
                        atoms[1],
                        point,
                        tuple(sorted(contacts)),
                    )
                )
    return tuple(sorted(findings, key=lambda item: (item.instance_path, item.marker_uuid)))

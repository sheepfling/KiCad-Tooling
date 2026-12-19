"""Review source junction markers without incident wire geometry."""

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
class OrphanJunction:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    uuid: str
    point: tuple[float, float]


def orphan_junctions(tree: VerifiedSchematicSourceTree) -> tuple[OrphanJunction, ...]:
    """Find junctions without a wire contact. Direct pin contacts may be intentional."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[OrphanJunction] = []
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = document.text, document.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for junction review")
        wires = wire_geometry(text, root)
        if wires.unsupported_reasons:
            raise ValueError("Unsupported wire geometry")
        for junction in schematic_nodes(text, root, "junction"):
            x, y, _ = schematic_at(text, junction, angle_required=False)
            nodes = schematic_nodes(text, junction, "uuid")
            atoms = sexpr_atoms(text, nodes[0]) if len(nodes) == 1 else ()
            if len(atoms) != 2 or not atoms[1]:
                raise ValueError("Junction requires a unique UUID")
            point = (x, y)
            if any(dist(point, end.point) <= POINT_TOLERANCE_MM for end in wires.wire_ends):
                continue
            if any(
                (measurement := point_to_segment(point, segment.start, segment.end)) is not None
                and measurement[0] <= POINT_TOLERANCE_MM
                for segment in wires.wire_segments
            ):
                continue
            findings.append(
                OrphanJunction(
                    binding.source_path,
                    binding.source_sha256,
                    digest,
                    binding.sheet_instance_path,
                    atoms[1],
                    point,
                )
            )
    return tuple(sorted(findings, key=lambda item: (item.instance_path, item.uuid)))

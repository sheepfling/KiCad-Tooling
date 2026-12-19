"""Review no-connect markers coincident with source label anchors."""

from dataclasses import dataclass
from math import dist

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import (
    schematic_at,
    schematic_nodes,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION, LabelAnchor
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import label_anchors


@dataclass(frozen=True, slots=True)
class NoConnectLabelContact:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    marker_uuid: str
    marker: tuple[float, float]
    labels: tuple[LabelAnchor, ...]


def no_connect_label_contacts(
    tree: VerifiedSchematicSourceTree,
) -> tuple[NoConnectLabelContact, ...]:
    """Find label anchors sharing a no-connect marker position."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[NoConnectLabelContact] = []
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = document.text, document.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for no-connect label review")
        labels = label_anchors(text, root)
        if labels.unsupported_reasons:
            raise ValueError("Unsupported label geometry")
        for marker in schematic_nodes(text, root, "no_connect"):
            x, y, _ = schematic_at(text, marker, angle_required=False)
            nodes = schematic_nodes(text, marker, "uuid")
            atoms = sexpr_atoms(text, nodes[0]) if len(nodes) == 1 else ()
            if len(atoms) != 2 or not atoms[1]:
                raise ValueError("No-connect marker requires a unique UUID")
            contacts = tuple(
                sorted(
                    (
                        label
                        for label in labels.labels
                        if dist((x, y), label.point) <= POINT_TOLERANCE_MM
                    ),
                    key=lambda label: label.uuid,
                )
            )
            if contacts:
                findings.append(
                    NoConnectLabelContact(
                        binding.source_path,
                        binding.source_sha256,
                        digest,
                        binding.sheet_instance_path,
                        atoms[1],
                        (x, y),
                        contacts,
                    )
                )
    return tuple(sorted(findings, key=lambda item: (item.instance_path, item.marker_uuid)))

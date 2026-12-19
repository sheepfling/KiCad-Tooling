"""Review no-connect markers without a source contact or wire attachment."""

from dataclasses import dataclass

from .kicad_sexpr import sexpr_atoms
from .schematic_contacts import SchematicContacts, schematic_contacts
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import (
    schematic_at,
    schematic_nodes,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_geometry_types import SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import label_anchors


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
        contacts = schematic_contacts(text, root)
        labels = label_anchors(text, root)
        if labels.unsupported_reasons:
            raise ValueError("Unsupported schematic label geometry")
        contacts = SchematicContacts(
            (*contacts.terminals, *(label.point for label in labels.labels)), contacts.segments
        )
        seen: set[str] = set()
        for marker in markers:
            nodes = schematic_nodes(text, marker, "uuid")
            atoms = sexpr_atoms(text, nodes[0]) if len(nodes) == 1 else ()
            if len(atoms) != 2 or not atoms[1] or atoms[1] in seen:
                raise ValueError("No-connect markers require distinct UUIDs")
            seen.add(atoms[1])
            x, y, _ = schematic_at(text, marker, angle_required=False)
            point = (x, y)
            if contacts.touches(point):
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

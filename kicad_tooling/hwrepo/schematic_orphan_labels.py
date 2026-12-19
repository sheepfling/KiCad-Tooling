"""Review label anchors without a source contact."""

from dataclasses import dataclass
from math import dist

from .schematic_contacts import schematic_contacts
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import schematic_root, schematic_scalar, source_tree_sha256
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION, LabelAnchor
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import label_anchors


@dataclass(frozen=True, slots=True)
class OrphanLabel:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    label: LabelAnchor


def orphan_labels(tree: VerifiedSchematicSourceTree) -> tuple[OrphanLabel, ...]:
    """Find labels without pins, wires, buses or another co-located label."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[OrphanLabel] = []
    for binding in schematic_instance_bindings(tree):
        doc = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        text, root = doc.text, doc.root
        if schematic_scalar(text, root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for label review")
        labels = label_anchors(text, root)
        if labels.unsupported_reasons:
            raise ValueError("Unsupported schematic label geometry")
        if not labels.labels:
            continue
        contacts = schematic_contacts(text, root)
        for index, label in enumerate(labels.labels):
            if contacts.touches(label.point) or any(
                index != other_index and dist(label.point, other.point) <= POINT_TOLERANCE_MM
                for other_index, other in enumerate(labels.labels)
            ):
                continue
            findings.append(
                OrphanLabel(
                    binding.source_path,
                    binding.source_sha256,
                    digest,
                    binding.sheet_instance_path,
                    label,
                )
            )
    return tuple(sorted(findings, key=lambda item: (item.instance_path, item.label.uuid)))

"""Source-bound label anchors on unsplit wire interiors."""

from dataclasses import dataclass
from math import dist

from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_primitives import point_to_segment
from .schematic_geometry_source import schematic_root, schematic_scalar, source_tree_sha256
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION, LabelAnchor
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import label_anchors, wire_geometry


@dataclass(frozen=True, slots=True)
class LabelWireInterior:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    label: LabelAnchor
    wire_uuid: str
    start: tuple[float, float]
    end: tuple[float, float]


def label_wire_interiors(tree: VerifiedSchematicSourceTree) -> tuple[LabelWireInterior, ...]:
    """Find label anchors on strict wire interiors lacking an explicit endpoint."""

    files = tree.source_files_by_path
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[LabelWireInterior] = []
    for binding in schematic_instance_bindings(tree):
        doc = schematic_root(files[binding.source_path].contents)
        if schematic_scalar(doc.text, doc.root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic version for label wire interiors")
        labels = label_anchors(doc.text, doc.root)
        wires = wire_geometry(doc.text, doc.root)
        if labels.unsupported_reasons or wires.unsupported_reasons:
            raise ValueError("Unsupported label or wire geometry")
        for label in labels.labels:
            if any(dist(label.point, end.point) <= POINT_TOLERANCE_MM for end in wires.wire_ends):
                continue
            for segment in wires.wire_segments:
                measurement = point_to_segment(label.point, segment.start, segment.end)
                if measurement is None:
                    continue
                distance, along, length = measurement
                if (
                    distance <= POINT_TOLERANCE_MM
                    and min(along, length - along) > POINT_TOLERANCE_MM
                ):
                    findings.append(
                        LabelWireInterior(
                            binding.source_path,
                            binding.source_sha256,
                            digest,
                            binding.sheet_instance_path,
                            label,
                            segment.uuid,
                            segment.start,
                            segment.end,
                        )
                    )
    return tuple(
        sorted(findings, key=lambda item: (item.instance_path, item.label.uuid, item.wire_uuid))
    )

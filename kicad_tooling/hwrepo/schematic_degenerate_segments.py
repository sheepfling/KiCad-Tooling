"""Review zero-length schematic wire and bus segments."""

from dataclasses import dataclass
from math import dist

from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import schematic_root, schematic_scalar, source_tree_sha256
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import wire_geometry


@dataclass(frozen=True, slots=True)
class DegenerateSegment:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    kind: str
    uuid: str
    start: tuple[float, float]
    end: tuple[float, float]


def degenerate_segments(tree: VerifiedSchematicSourceTree) -> tuple[DegenerateSegment, ...]:
    """Find segments whose endpoints coincide within the source geometry tolerance."""
    digest = source_tree_sha256(tree.source_hashes)
    findings: list[DegenerateSegment] = []
    for binding in schematic_instance_bindings(tree):
        doc = schematic_root(tree.source_files_by_path[binding.source_path].contents)
        if schematic_scalar(doc.text, doc.root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for segment review")
        for kind in ("wire", "bus"):
            geometry = wire_geometry(doc.text, doc.root, kind=kind)
            if geometry.unsupported_reasons:
                raise ValueError("Unsupported schematic segment geometry")
            for segment in geometry.wire_segments:
                if dist(segment.start, segment.end) <= POINT_TOLERANCE_MM:
                    findings.append(
                        DegenerateSegment(
                            binding.source_path,
                            binding.source_sha256,
                            digest,
                            binding.sheet_instance_path,
                            kind,
                            segment.uuid,
                            segment.start,
                            segment.end,
                        )
                    )
    return tuple(
        sorted(findings, key=lambda item: (item.instance_path, item.kind, item.uuid, item.start))
    )

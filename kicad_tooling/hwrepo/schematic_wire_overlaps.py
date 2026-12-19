"""Detect overlapping orthogonal wire interiors in source schematics."""

from dataclasses import dataclass

from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import schematic_root, schematic_scalar, source_tree_sha256
from .schematic_geometry_types import POINT_TOLERANCE_MM, SUPPORTED_SCHEMATIC_VERSION, WireSegment
from .schematic_source_tree import schematic_instance_bindings
from .schematic_wire_geometry import wire_geometry


@dataclass(frozen=True, slots=True)
class WireInteriorOverlap:
    source: str
    source_sha256: str
    tree_sha256: str
    instance_path: str
    first_uuid: str
    second_uuid: str
    start: tuple[float, float]
    end: tuple[float, float]
    length_mm: float


def _axis(segment: WireSegment) -> int | None:
    dx = abs(segment.start[0] - segment.end[0])
    dy = abs(segment.start[1] - segment.end[1])
    if dx > POINT_TOLERANCE_MM and dy <= POINT_TOLERANCE_MM:
        return 0
    if dy > POINT_TOLERANCE_MM and dx <= POINT_TOLERANCE_MM:
        return 1
    return None


def overlapping_wire_segments(
    segments: tuple[WireSegment, ...],
) -> tuple[tuple[str, str, tuple[float, float], tuple[float, float], float], ...]:
    """Return positive-length collinear overlaps between distinct wire objects."""
    found: set[tuple[str, str, tuple[float, float], tuple[float, float], float]] = set()
    for index, first in enumerate(segments):
        axis = _axis(first)
        if axis is None:
            continue
        other = 1 - axis
        for second in segments[index + 1 :]:
            if first.uuid == second.uuid or _axis(second) != axis:
                continue
            if abs(first.start[other] - second.start[other]) > POINT_TOLERANCE_MM:
                continue
            a, b = sorted((first.start[axis], first.end[axis]))
            c, d = sorted((second.start[axis], second.end[axis]))
            low, high = max(a, c), min(b, d)
            if high - low <= POINT_TOLERANCE_MM:
                continue
            fixed = round((first.start[other] + second.start[other]) / 2, 6)
            start = (round(low, 6), fixed) if axis == 0 else (fixed, round(low, 6))
            end = (round(high, 6), fixed) if axis == 0 else (fixed, round(high, 6))
            first_id, second_id = sorted((first.uuid, second.uuid))
            found.add((first_id, second_id, start, end, round(high - low, 6)))
    return tuple(sorted(found))


def wire_overlap_findings(tree: VerifiedSchematicSourceTree) -> tuple[WireInteriorOverlap, ...]:
    """Scan each verified sheet occurrence independently."""
    digest = source_tree_sha256(tree.source_hashes)
    files = tree.source_files_by_path
    findings: list[WireInteriorOverlap] = []
    for binding in schematic_instance_bindings(tree):
        document = schematic_root(files[binding.source_path].contents)
        if schematic_scalar(document.text, document.root, "version") != SUPPORTED_SCHEMATIC_VERSION:
            raise ValueError("Unsupported schematic format for wire overlaps")
        wires = wire_geometry(document.text, document.root)
        if wires.unsupported_reasons:
            raise ValueError("Unsupported schematic wire geometry")
        for first, second, start, end, length in overlapping_wire_segments(wires.wire_segments):
            findings.append(
                WireInteriorOverlap(
                    binding.source_path,
                    binding.source_sha256,
                    digest,
                    binding.sheet_instance_path,
                    first,
                    second,
                    start,
                    end,
                    length,
                )
            )
    return tuple(findings)

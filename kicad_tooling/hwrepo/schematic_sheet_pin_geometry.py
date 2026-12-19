"""Bounded wire endpoint proximity for hierarchical sheet pins."""

from dataclasses import dataclass
from math import dist
from pathlib import Path

from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_primitives import point_to_segment
from .schematic_geometry_source import schematic_root
from .schematic_geometry_types import (
    DISTANCE_COMPARISON_EPSILON_MM,
    MAX_LABEL_ENDPOINT_GAP_MM,
    POINT_TOLERANCE_MM,
)
from .schematic_hierarchical_labels import HierarchicalBoundary, HierarchicalLabelAnchor
from .schematic_source_tree import verified_schematic_sources
from .schematic_wire_geometry import (
    SchematicWireGeometryResult,
    label_anchors,
    no_connect_points,
    wire_geometry,
)
from .source_state_models import SourceHashInventory


@dataclass(frozen=True, slots=True)
class SheetPinWireNearMiss:
    boundary: HierarchicalBoundary
    pin: HierarchicalLabelAnchor
    wire_uuid: str
    endpoint: tuple[float, float]
    distance_mm: float


def sheet_pin_wire_near_misses(
    root: Path,
    root_path: str,
    project_directory: str,
    hashes: SourceHashInventory,
    boundaries: tuple[HierarchicalBoundary, ...],
    tree: VerifiedSchematicSourceTree | None = None,
) -> tuple[SheetPinWireNearMiss, ...]:
    """Review pins close to a wire end while excluding exact segment contacts."""
    if tree is None:
        tree = verified_schematic_sources(root, root_path, project_directory, hashes)
    elif (
        tree.root_path != root_path
        or tree.project_directory != project_directory
        or any(hashes.get(path) != digest for path, digest in tree.source_hashes.items())
    ):
        raise ValueError("Retained hierarchy source does not match the requested inventory")
    files = tree.source_files_by_path
    geometry: dict[str, SchematicWireGeometryResult] = {}
    terminals: dict[str, tuple[tuple[float, float], ...]] = {}
    findings: list[SheetPinWireNearMiss] = []
    for boundary in boundaries:
        parent = boundary.interface.parent
        if parent not in geometry:
            document = schematic_root(files[parent].contents)
            result = wire_geometry(document.text, document.root)
            if result.unsupported_reasons:
                raise ValueError("Unsupported schematic wire geometry")
            labels = label_anchors(document.text, document.root)
            if labels.unsupported_reasons:
                raise ValueError("Unsupported schematic label geometry")
            terminals[parent] = (
                *(label.point for label in labels.labels),
                *no_connect_points(document.text, document.root),
            )
            geometry[parent] = result
        wires = geometry[parent]
        for pin in boundary.parents:
            if any(dist(pin.point, point) <= POINT_TOLERANCE_MM for point in terminals[parent]):
                continue
            if any(
                (measurement := point_to_segment(pin.point, segment.start, segment.end)) is not None
                and measurement[0] <= POINT_TOLERANCE_MM
                for segment in wires.wire_segments
            ):
                continue
            for endpoint in wires.wire_ends:
                distance = dist(pin.point, endpoint.point)
                if (
                    POINT_TOLERANCE_MM
                    < distance
                    <= MAX_LABEL_ENDPOINT_GAP_MM + DISTANCE_COMPARISON_EPSILON_MM
                ):
                    findings.append(
                        SheetPinWireNearMiss(
                            boundary, pin, endpoint.uuid, endpoint.point, round(distance, 6)
                        )
                    )
    return tuple(
        sorted(
            findings,
            key=lambda item: (
                item.boundary.interface.sheet_instance_path,
                item.pin.uuid,
                item.wire_uuid,
                item.endpoint,
            ),
        )
    )

"""Review sheet pins placed on the strict interior of a wire segment."""

from dataclasses import dataclass
from math import dist

from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_primitives import point_to_segment
from .schematic_geometry_source import schematic_root
from .schematic_geometry_types import POINT_TOLERANCE_MM
from .schematic_hierarchical_labels import HierarchicalBoundary, HierarchicalLabelAnchor
from .schematic_wire_geometry import junction_points, wire_geometry


@dataclass(frozen=True, slots=True)
class SheetPinWireInterior:
    boundary: HierarchicalBoundary
    pin: HierarchicalLabelAnchor
    wire_uuid: str
    start: tuple[float, float]
    end: tuple[float, float]


def sheet_pin_wire_interiors(
    tree: VerifiedSchematicSourceTree, boundaries: tuple[HierarchicalBoundary, ...]
) -> tuple[SheetPinWireInterior, ...]:
    """Find interior overlaps without an explicit endpoint or junction at the pin."""
    findings: list[SheetPinWireInterior] = []
    for boundary in boundaries:
        document = schematic_root(tree.source_files_by_path[boundary.interface.parent].contents)
        wires = wire_geometry(document.text, document.root)
        junctions = junction_points(document.text, document.root)
        if wires.unsupported_reasons or junctions.unsupported_reasons:
            raise ValueError("Unsupported sheet pin wire or junction geometry")
        for pin in boundary.parents:
            if any(dist(pin.point, point) <= POINT_TOLERANCE_MM for point in junctions.junctions):
                continue
            if any(dist(pin.point, end.point) <= POINT_TOLERANCE_MM for end in wires.wire_ends):
                continue
            for segment in wires.wire_segments:
                measurement = point_to_segment(pin.point, segment.start, segment.end)
                if measurement is None:
                    continue
                distance, along, length = measurement
                if (
                    distance <= POINT_TOLERANCE_MM
                    and min(along, length - along) > POINT_TOLERANCE_MM
                ):
                    findings.append(
                        SheetPinWireInterior(
                            boundary, pin, segment.uuid, segment.start, segment.end
                        )
                    )
    return tuple(
        sorted(
            findings,
            key=lambda item: (
                item.boundary.interface.sheet_instance_path,
                item.pin.uuid,
                item.wire_uuid,
            ),
        )
    )

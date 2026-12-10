"""Source-bound mapping between KiCad no-connect markers and placed pins."""

from __future__ import annotations

import math
from collections.abc import Iterable

from .kicad_sexpr import SExprSpan
from .schematic_geometry_no_connect_types import (
    SchematicNoConnectMarker,
    SchematicNoConnectPin,
)
from .schematic_geometry_source import schematic_at, schematic_nodes, schematic_scalar
from .schematic_geometry_types import (
    POINT_TOLERANCE_MM,
    SchematicPin,
)


def schematic_no_connect_markers(
    source: str,
    root: SExprSpan,
    pins: Iterable[SchematicPin],
    *,
    source_path: str,
    source_sha256: str,
    sheet_instance_path: str,
) -> tuple[SchematicNoConnectMarker, ...]:
    """Retain marker identity and conservative pin matches from one sheet instance."""
    placed_pins = tuple(pins)
    markers: list[SchematicNoConnectMarker] = []
    for node in schematic_nodes(source, root, "no_connect"):
        marker_uuid = schematic_scalar(source, node, "uuid")
        x, y, _angle = schematic_at(source, node, angle_required=False)
        point = (x, y)
        matches = tuple(
            sorted(
                (
                    SchematicNoConnectPin(
                        reference=pin.reference,
                        number=pin.number,
                        symbol_uuid=pin.symbol_uuid,
                        pin_uuid=pin.pin_uuid,
                    )
                    for pin in placed_pins
                    if math.dist(pin.tip, point) <= POINT_TOLERANCE_MM
                ),
                key=lambda pin: (pin.reference.casefold(), pin.reference, pin.number),
            )
        )
        markers.append(
            SchematicNoConnectMarker(
                marker_uuid=marker_uuid,
                point_mm=point,
                source_path=source_path,
                source_sha256=source_sha256,
                sheet_instance_path=sheet_instance_path,
                matched_pins=matches,
            )
        )
    return tuple(sorted(markers, key=lambda marker: (marker.point_mm, marker.marker_uuid)))

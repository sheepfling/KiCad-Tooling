"""Source contact geometry shared by schematic marker reviews."""

from dataclasses import dataclass
from math import dist

from .kicad_sexpr import SExprSpan
from .schematic_geometry_primitives import point_to_segment
from .schematic_geometry_source import schematic_at, schematic_library_symbols, schematic_nodes
from .schematic_geometry_types import POINT_TOLERANCE_MM, WireSegment
from .schematic_symbol_geometry import pins_for_instance
from .schematic_wire_geometry import wire_geometry


@dataclass(frozen=True, slots=True)
class SchematicContacts:
    terminals: tuple[tuple[float, float], ...]
    segments: tuple[WireSegment, ...]

    def touches(self, point: tuple[float, float]) -> bool:
        return any(
            dist(point, terminal) <= POINT_TOLERANCE_MM for terminal in self.terminals
        ) or any(
            (measurement := point_to_segment(point, segment.start, segment.end)) is not None
            and measurement[0] <= POINT_TOLERANCE_MM
            for segment in self.segments
        )


def schematic_contacts(text: str, root: SExprSpan) -> SchematicContacts:
    """Collect pin tips and wire/bus segments, rejecting unsupported geometry."""
    libraries = schematic_library_symbols(text, root)
    terminals: list[tuple[float, float]] = []
    for symbol in schematic_nodes(text, root, "symbol"):
        pins, issue = pins_for_instance(text, symbol, libraries, include_virtual_symbols=True)
        if issue:
            raise ValueError(f"Unsupported symbol pin geometry: {issue}")
        terminals.extend(pin.tip for pin in pins)
    for sheet in schematic_nodes(text, root, "sheet"):
        for pin in schematic_nodes(text, sheet, "pin"):
            x, y, _ = schematic_at(text, pin, angle_required=True)
            terminals.append((x, y))
    wires = wire_geometry(text, root)
    buses = wire_geometry(text, root, kind="bus")
    if wires.unsupported_reasons or buses.unsupported_reasons:
        raise ValueError("Unsupported schematic wire or bus geometry")
    return SchematicContacts(tuple(terminals), (*wires.wire_segments, *buses.wire_segments))

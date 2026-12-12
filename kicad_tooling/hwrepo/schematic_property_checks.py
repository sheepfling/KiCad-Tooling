"""Deterministic predicates for schematic property integrity review."""

from __future__ import annotations

from dataclasses import dataclass

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_source import schematic_nodes, schematic_root, schematic_scalar


@dataclass(frozen=True, slots=True)
class SchematicDuplicateValuePropertyConflict:
    """One placed symbol with multiple distinct raw Value property texts."""

    symbol_uuid: str
    values: tuple[str, ...]


def schematic_duplicate_value_property_conflicts(
    source: bytes,
) -> tuple[SchematicDuplicateValuePropertyConflict, ...]:
    """Find placed symbols with duplicate, conflicting ``Value`` property texts."""
    document = schematic_root(source)
    conflicts: list[SchematicDuplicateValuePropertyConflict] = []
    for symbol in schematic_nodes(document.text, document.root, "symbol"):
        symbol_uuid = schematic_scalar(document.text, symbol, "uuid")
        values: list[str] = []
        for prop in schematic_nodes(document.text, symbol, "property"):
            atoms = sexpr_atoms(document.text, prop)
            if len(atoms) != 3:
                raise ValueError("Malformed placed-symbol property in KiCad schematic")
            if atoms[1] == "Value":
                values.append(atoms[2])
        if len(values) > 1 and len(set(values)) > 1:
            conflicts.append(
                SchematicDuplicateValuePropertyConflict(
                    symbol_uuid=symbol_uuid,
                    values=tuple(values),
                )
            )
    return tuple(sorted(conflicts, key=lambda item: (item.symbol_uuid, item.values)))

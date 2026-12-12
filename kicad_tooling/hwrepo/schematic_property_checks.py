"""Deterministic predicates for schematic property integrity review."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_source import schematic_nodes, schematic_root, schematic_scalar

SchematicPropertyName = Literal["Value", "Footprint", "Datasheet", "Description"]


@dataclass(frozen=True, slots=True)
class SchematicDuplicatePropertyConflict:
    """One placed symbol with multiple distinct raw property texts."""

    property_name: SchematicPropertyName
    symbol_uuid: str
    values: tuple[str, ...]


def schematic_duplicate_property_conflicts(
    source: bytes,
    property_name: SchematicPropertyName,
) -> tuple[SchematicDuplicatePropertyConflict, ...]:
    """Find placed symbols with conflicting duplicate values for one standard property."""
    document = schematic_root(source)
    conflicts: list[SchematicDuplicatePropertyConflict] = []
    for symbol in schematic_nodes(document.text, document.root, "symbol"):
        symbol_uuid = schematic_scalar(document.text, symbol, "uuid")
        property_texts: list[str] = []
        for prop in schematic_nodes(document.text, symbol, "property"):
            atoms = sexpr_atoms(document.text, prop)
            if len(atoms) != 3:
                raise ValueError("Malformed placed-symbol property in KiCad schematic")
            if atoms[1].casefold() == property_name.casefold():
                property_texts.append(atoms[2])
        if len(property_texts) > 1 and len(set(property_texts)) > 1:
            conflicts.append(
                SchematicDuplicatePropertyConflict(
                    property_name=property_name,
                    symbol_uuid=symbol_uuid,
                    values=tuple(property_texts),
                )
            )
    return tuple(sorted(conflicts, key=lambda item: (item.symbol_uuid, item.values)))


def schematic_duplicate_value_property_conflicts(
    source: bytes,
) -> tuple[SchematicDuplicatePropertyConflict, ...]:
    """Find placed symbols with duplicate, conflicting ``Value`` property texts."""
    return schematic_duplicate_property_conflicts(source, "Value")


def schematic_duplicate_footprint_property_conflicts(
    source: bytes,
) -> tuple[SchematicDuplicatePropertyConflict, ...]:
    """Find placed symbols with duplicate, conflicting ``Footprint`` property texts."""
    return schematic_duplicate_property_conflicts(source, "Footprint")

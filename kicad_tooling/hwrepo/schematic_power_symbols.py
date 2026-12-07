"""Extract global power-symbol names from a verified KiCad schematic tree."""

from __future__ import annotations

from .kicad_sexpr import sexpr_atoms
from .schematic_geometry_models import VerifiedSchematicSourceTree
from .schematic_geometry_source import (
    schematic_library_symbols,
    schematic_nodes,
    schematic_property,
    schematic_root,
    schematic_scalar,
    source_tree_sha256,
)
from .schematic_power_symbol_models import SchematicPowerSymbolNames


def schematic_power_symbol_names(
    source_tree: VerifiedSchematicSourceTree,
    *,
    netlist_sha256: str,
) -> SchematicPowerSymbolNames:
    """Retain names only from placed symbols declared global by embedded source."""
    names: set[str] = set()
    for source_file in source_tree.source_files:
        document = schematic_root(source_file.contents)
        source = document.text
        root = document.root
        libraries = schematic_library_symbols(source, root)
        for placed in schematic_nodes(source, root, "symbol"):
            library_id = schematic_scalar(source, placed, "lib_id")
            library = libraries.get(library_id)
            if library is None:
                continue
            power_nodes = schematic_nodes(source, library, "power")
            if len(power_nodes) != 1 or sexpr_atoms(source, power_nodes[0]) != ("power", "global"):
                continue
            value = schematic_property(source, placed, "Value")
            if value:
                names.add(value)

    hashes = source_tree.source_hashes
    return SchematicPowerSymbolNames(
        source_tree_sha256=source_tree_sha256(hashes),
        source_hashes=hashes,
        netlist_sha256=netlist_sha256,
        names=tuple(sorted(names, key=lambda name: (name.casefold(), name))),
    )

"""Load source-bound global-power-symbol context from tooling fixtures."""

from __future__ import annotations

import hashlib
from pathlib import Path

from kicad_tooling.hwrepo.schematic_geometry_models import (
    SchematicSourceFile,
    VerifiedSchematicSourceTree,
)
from kicad_tooling.hwrepo.schematic_power_symbol_models import SchematicPowerSymbolNames
from kicad_tooling.hwrepo.schematic_power_symbols import schematic_power_symbol_names


def fixture_power_symbol_context(
    fixture_directory: str,
    source_name: str,
    *,
    netlist_sha256: str,
) -> SchematicPowerSymbolNames:
    """Parse one fixture schematic into a verified source-bound context."""
    fixture_root = Path(__file__).parent / "fixtures/design_lint" / fixture_directory
    source_path = f"tests/fixtures/design_lint/{fixture_directory}/{source_name}"
    source_bytes = (fixture_root / source_name).read_bytes()
    source_file = SchematicSourceFile(
        source_path=source_path,
        source_sha256=hashlib.sha256(source_bytes).hexdigest(),
        contents=source_bytes,
    )
    source_tree = VerifiedSchematicSourceTree(
        root_path=source_path,
        project_directory=f"tests/fixtures/design_lint/{fixture_directory}",
        source_files=(source_file,),
    )
    return schematic_power_symbol_names(source_tree, netlist_sha256=netlist_sha256)

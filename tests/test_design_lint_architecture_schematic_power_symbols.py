"""Keep schematic power-symbol context extraction focused and source-bound."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
]

ROOT = Path(__file__).parents[1]
HWREPO = ROOT / "kicad_tooling/hwrepo"
MAX_LINES = 500


def test_power_symbol_source_context_has_small_typed_owners() -> None:
    scan = HWREPO / "schematic_power_symbols.py"
    models = HWREPO / "schematic_power_symbol_models.py"

    assert len(scan.read_text(encoding="utf-8").splitlines()) < MAX_LINES
    assert len(models.read_text(encoding="utf-8").splitlines()) < MAX_LINES
    tree = ast.parse(scan.read_text(encoding="utf-8"), filename=scan.name)
    imports = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }

    assert "schematic_geometry_source" in imports
    assert "schematic_geometry" not in imports
    assert "design_lint" not in imports


def test_usb_named_rail_rule_catalog_references_context_owners() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.usb_signal_on_named_rail"
    )

    assert "kicad_tooling/hwrepo/schematic_power_symbols.py#schematic_power_symbol_names" in (
        rule.implementation_refs
    )
    assert "kicad_tooling/hwrepo/schematic_power_symbol_models.py#SchematicPowerSymbolNames" in (
        rule.implementation_refs
    )

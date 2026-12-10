"""Keep schematic geometry lint separated by source and behavior."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import (
    FACADE_MAX_LINES,
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
)
from tests.lint_architecture_support import (
    line_count as _line_count,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

SCHEMATIC_GEOMETRY_MODULES = (
    "schematic_geometry_models.py",
    "schematic_geometry_types.py",
    "schematic_geometry_source.py",
    "schematic_geometry_no_connect.py",
    "schematic_geometry_no_connect_types.py",
    "schematic_geometry_primitives.py",
    "schematic_symbol_geometry.py",
    "schematic_pin_geometry.py",
    "schematic_wire_geometry.py",
    "schematic_text_geometry.py",
    "schematic_obstruction_geometry.py",
    "schematic_geometry_scan.py",
    "schematic_geometry_tree.py",
    "schematic_source_tree.py",
)


def test_schematic_geometry_stays_split_by_responsibility() -> None:
    facade = HWREPO / "schematic_geometry.py"
    modules = [HWREPO / name for name in SCHEMATIC_GEOMETRY_MODULES]

    assert _line_count(facade) < FACADE_MAX_LINES
    assert all(path.is_file() for path in modules)
    module_sizes = {path.name: _line_count(path) for path in modules}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= IMPLEMENTATION_MAX_LINES
    }

    assert not oversized, (
        "Keep schematic geometry parsing, check themes, and scan coordination in "
        f"reviewable modules below 500 lines; oversized modules: {oversized}"
    )


def test_schematic_geometry_rule_refs_point_to_the_owning_modules() -> None:
    catalog = HWREPO / "design-lint-rules.json"

    assert "kicad_tooling/hwrepo/schematic_geometry.py#" not in catalog.read_text(encoding="utf-8")


def test_schematic_geometry_scan_returns_a_named_result_from_its_capture_owner() -> None:
    coverage = HWREPO / "design_lint_schematic_coverage.py"
    tree = ast.parse(coverage.read_text(encoding="utf-8"), filename=coverage.name)
    result = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "SchematicGeometryScanResult"
    )
    scan_function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_schematic_geometry"
    )

    assert {node.target.id for node in result.body if isinstance(node, ast.AnnAssign)} == {
        "scan",
        "coverage",
    }
    assert scan_function.returns is not None
    assert ast.unparse(scan_function.returns) == "SchematicGeometryScanResult"
    assert "SchematicGeometryScanResult" not in (HWREPO / "models.py").read_text(encoding="utf-8")


def test_schematic_geometry_scan_uses_catalog_resolved_rule_modes() -> None:
    coverage = HWREPO / "design_lint_schematic_coverage.py"
    tree = ast.parse(coverage.read_text(encoding="utf-8"), filename=coverage.name)
    scan_function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_schematic_geometry"
    )
    parameters = {item.arg: item.annotation for item in scan_function.args.args}
    assert parameters.get("rule_modes") is not None
    assert ast.unparse(parameters["rule_modes"]) == "DesignLintRuleModeIndex"
    assert not any(
        isinstance(node, ast.Attribute) and node.attr == "rule_overrides"
        for node in ast.walk(scan_function)
    )
    coverage_function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "schematic_geometry_coverage"
    )
    coverage_parameters = {item.arg: item.annotation for item in coverage_function.args.args}
    assert coverage_parameters.get("mode_selection") is not None
    assert ast.unparse(coverage_parameters["mode_selection"]) == (
        "SchematicGeometryRuleModeSelection"
    )


@pytest.mark.schematic_lint
def test_embedded_library_symbol_index_uses_a_named_read_only_route() -> None:
    path = HWREPO / "schematic_geometry_source.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    contract = next(
        node
        for node in tree.body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "SchematicLibrarySymbolSpansByName"
    )
    assert contract.value is not None
    assert ast.unparse(contract.value) == "Mapping[str, _Span]"

    parser = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "schematic_library_symbols"
    )
    assert parser.returns is not None
    assert ast.unparse(parser.returns) == "SchematicLibrarySymbolSpansByName"
    result = next(node for node in reversed(parser.body) if isinstance(node, ast.Return))
    assert result.value is not None
    assert ast.unparse(result.value) == "MappingProxyType(result)"

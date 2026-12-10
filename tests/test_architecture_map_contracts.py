"""Source-derived checks for the repository architecture map."""

from __future__ import annotations

import ast
import re
import tomllib
from functools import cache
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.surface_models import ToolSurfacesCatalog

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_ARCHITECTURE_MAP = _REPOSITORY_ROOT / "docs/ARCHITECTURE_MAP.md"


def _table_rows(section: str, header_prefix: str) -> list[list[str]]:
    lines = _ARCHITECTURE_MAP.read_text(encoding="utf-8").splitlines()
    heading = f"## {section}"
    section_start = next(index for index, line in enumerate(lines) if line == heading)
    table_start = next(
        index
        for index in range(section_start + 1, len(lines))
        if lines[index].startswith(header_prefix)
    )

    rows: list[list[str]] = []
    for line in lines[table_start + 1 :]:
        if not line.startswith("|"):
            break
        if line.startswith("| ---"):
            continue
        rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


def test_architecture_map_owner_paths_and_cli_entrypoint_match_the_checkout() -> None:
    architecture_map = _ARCHITECTURE_MAP.read_text(encoding="utf-8")
    pyproject = tomllib.loads((_REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["scripts"]["kicad-team"] == "kicad_tooling.__main__:main"
    assert "CLI[CLI: __main__.py dispatcher and focused commands]" in architecture_map

    rows = _table_rows("Owners and authority", "| Capability")
    missing: list[str] = []
    for capability, owner_cell, *_ in rows:
        for reference in re.findall(r"`([^`]+\.py)`", owner_cell):
            path = Path(reference)
            candidates = (
                _REPOSITORY_ROOT / path,
                _REPOSITORY_ROOT / "kicad_tooling" / path,
                _REPOSITORY_ROOT / "kicad_tooling/hwrepo" / path,
            )
            if not any(candidate.is_file() for candidate in candidates):
                missing.append(f"{capability}: {reference}")

    assert rows, "The capability ownership table must remain readable"
    assert not missing, "Architecture map names missing Python owners:\n" + "\n".join(missing)


@cache
def _top_level_functions(module_name: str) -> tuple[tuple[Path, frozenset[str]], ...]:
    modules = tuple((_REPOSITORY_ROOT / "kicad_tooling").rglob(f"{module_name}.py"))
    results: list[tuple[Path, frozenset[str]]] = []
    for path in modules:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        functions = frozenset(
            node.name
            for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
        results.append((path, functions))
    return tuple(results)


def test_representative_operation_routes_name_live_callable_owners() -> None:
    rows = _table_rows("Representative operation routes", "| Operation")
    unresolved: list[str] = []
    routed_rows = 0

    for row in rows:
        operation, owner_cell, *_ = row
        references = [
            (module_name, function_name)
            for code in re.findall(r"`([^`]+)`", owner_cell)
            for module_name, function_name in re.findall(
                r"(?<![\w.])([a-z][a-z0-9_]*)\.([a-z][a-z0-9_]*)\b", code
            )
            if function_name != "py"
        ]
        if not references:
            unresolved.append(f"{operation}: no module.function owner is documented")
            continue

        routed_rows += 1
        for module_name, function_name in references:
            definitions = [
                path
                for path, functions in _top_level_functions(module_name)
                if function_name in functions
            ]
            if len(definitions) != 1:
                unresolved.append(
                    f"{operation}: {module_name}.{function_name} resolves to {definitions}"
                )

    assert rows, "The representative operation table must remain readable"
    assert routed_rows == len(rows), "Every representative route needs a callable owner"
    assert not unresolved, "Architecture map has stale callable owners:\n" + "\n".join(unresolved)


def test_representative_operation_routes_match_registered_surface_catalog() -> None:
    rows = _table_rows("Representative operation routes", "| Operation")
    catalog = read_model(
        _REPOSITORY_ROOT / "kicad_tooling/tool-surfaces.json",
        ToolSurfacesCatalog,
    )
    capabilities = {item.id: item for item in catalog.capabilities}
    reference_pattern = re.compile(r"\[surface-catalog:([a-z0-9-]+)(?:; entry=`([^`]+)`)?\]")
    unresolved: list[str] = []

    for row in rows:
        operation, _, _, surface_cell = row
        references = reference_pattern.findall(surface_cell)
        if not references:
            unresolved.append(f"{operation}: no surface-catalog reference is documented")
            continue

        for capability_id, entry in references:
            if capability_id == "none":
                if entry or len(references) != 1:
                    unresolved.append(f"{operation}: invalid no-surface marker")
                continue

            capability = capabilities.get(capability_id)
            if capability is None:
                unresolved.append(f"{operation}: unknown surface capability {capability_id}")
                continue

            registered_entries = {*capability.cli, *capability.mcp}
            if not entry or entry not in registered_entries:
                unresolved.append(
                    f"{operation}: {entry!r} is not a CLI or MCP entry for {capability_id}"
                )

    assert rows, "The representative operation table must remain readable"
    assert not unresolved, "Architecture map has stale surface mappings:\n" + "\n".join(unresolved)


def test_representative_operation_map_keeps_core_evidence_views_visible() -> None:
    rows = _table_rows("Representative operation routes", "| Operation")
    mapped_capabilities = {
        capability_id
        for row in rows
        for capability_id, _ in re.findall(
            r"\[surface-catalog:([a-z0-9-]+)(?:; entry=`([^`]+)`)?\]", row[3]
        )
    }

    assert {"connectivity-atlas", "power-tree-view"} <= mapped_capabilities

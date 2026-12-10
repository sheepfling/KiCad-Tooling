"""Shared paths and review limits for lint architecture tests."""

from __future__ import annotations

import ast
from inspect import getsource
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HWREPO = REPO_ROOT / "kicad_tooling" / "hwrepo"
TESTS = Path(__file__).resolve().parent

FACADE_MAX_LINES = 100
EVALUATOR_MAX_LINES = 200
IMPLEMENTATION_MAX_LINES = 500
THEME_SUITE_MAX_LINES = 500
SUPPORT_MODULE_MAX_LINES = 500
HOSTED_CI_COORDINATOR_MAX_LINES = 1_000


def line_count(path: Path) -> int:
    """Count source lines consistently across architecture suites."""
    return len(path.read_text(encoding="utf-8").splitlines())


def top_level_definitions(path: Path) -> set[str]:
    """List top-level model declarations and aliases in one source module."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    defined_names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            defined_names.add(node.name)
        elif isinstance(node, ast.Assign):
            defined_names.update(
                target.id for target in node.targets if isinstance(target, ast.Name)
            )
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            defined_names.add(node.target.id)
    return defined_names


def has_frozen_slots_dataclass(record_type: type[object]) -> bool:
    """Check that a test-owned validation record is immutable and compact."""
    tree = ast.parse(getsource(record_type))
    class_definition = next(node for node in tree.body if isinstance(node, ast.ClassDef))
    for decorator in class_definition.decorator_list:
        if not isinstance(decorator, ast.Call):
            continue
        if not isinstance(decorator.func, ast.Name) or decorator.func.id != "dataclass":
            continue
        arguments = {keyword.arg: keyword.value for keyword in decorator.keywords}
        values = tuple(arguments.get(name) for name in ("frozen", "slots"))
        if all(value is not None and ast.unparse(value) == "True" for value in values):
            return True
    return False


def legacy_shared_model_imports(names: tuple[str, ...]) -> list[str]:
    """Find tooling modules that import moved model owners from the registry."""
    legacy_imports: list[str] = []
    for path in sorted((REPO_ROOT / "kicad_tooling").rglob("*.py")):
        if path == HWREPO / "models.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module is not None
                and (node.module == "models" or node.module.endswith(".models"))
                and any(alias.name in names for alias in node.names)
            ):
                legacy_imports.append(path.relative_to(REPO_ROOT).as_posix())
    return sorted(set(legacy_imports))

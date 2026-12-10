"""Keep production services on domain-owned model imports."""

from __future__ import annotations

import ast
from importlib.util import resolve_name
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
_REGISTRY_MODULE = "kicad_tooling.hwrepo.models"
_REGISTRY_PATH = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/models.py"
_PRODUCTION_ROOTS = (
    _REPOSITORY_ROOT / "kicad_tooling",
    _REPOSITORY_ROOT / "scripts",
)


def _package_name(path: Path) -> str:
    relative = path.relative_to(_REPOSITORY_ROOT).with_suffix("")
    parts = relative.parts if relative.name == "__init__" else relative.parts[:-1]
    return ".".join(parts)


def _imported_modules(statement: ast.stmt, package: str) -> set[str]:
    if isinstance(statement, ast.Import):
        return {alias.name for alias in statement.names}
    if not isinstance(statement, ast.ImportFrom):
        return set()

    if statement.level:
        if not package:
            return set()
        try:
            base = resolve_name("." * statement.level + (statement.module or ""), package)
        except ImportError:
            return set()
    else:
        base = statement.module or ""

    modules: set[str] = {base} if base else set()
    modules.update(
        f"{base}.{alias.name}" for alias in statement.names if base and alias.name == "models"
    )
    return modules


def test_detector_covers_registry_import_forms() -> None:
    cases = (
        ("from kicad_tooling.hwrepo.models import ProjectConfig", "consumer"),
        ("from kicad_tooling.hwrepo import models", "consumer"),
        ("from .models import ProjectConfig", "kicad_tooling.hwrepo"),
        ("from . import models", "kicad_tooling.hwrepo"),
        ("import kicad_tooling.hwrepo.models as legacy_models", "consumer"),
    )

    for source, package in cases:
        tree = ast.parse(source)
        statement = tree.body[0]
        assert _REGISTRY_MODULE in _imported_modules(statement, package)


def test_registry_contains_only_owner_reexports() -> None:
    tree = ast.parse(_REGISTRY_PATH.read_text(encoding="utf-8"))
    violations: list[str] = []
    for statement in tree.body:
        if isinstance(statement, ast.ImportFrom):
            if statement.module == "__future__" or statement.level > 0:
                continue
        elif isinstance(statement, ast.Assign):
            if (
                len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name)
                and not statement.targets[0].id.startswith("_")
                and isinstance(statement.value, ast.Attribute)
            ):
                continue
        elif (
            isinstance(statement, ast.Expr)
            and isinstance(statement.value, ast.Constant)
            and isinstance(statement.value.value, str)
        ):
            continue
        violations.append(f"{statement.lineno}: {ast.unparse(statement)}")

    assert not violations, (
        "hwrepo/models.py is a compatibility registry; keep behavior and model definitions "
        "in their owners:\n" + "\n".join(violations)
    )


def test_production_modules_import_models_from_domain_owners() -> None:
    violations: list[str] = []
    for root in _PRODUCTION_ROOTS:
        for path in sorted(root.rglob("*.py")):
            if path == _REGISTRY_PATH:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            package = _package_name(path)
            for statement in ast.walk(tree):
                if isinstance(
                    statement, (ast.Import, ast.ImportFrom)
                ) and _REGISTRY_MODULE in _imported_modules(statement, package):
                    location = path.relative_to(_REPOSITORY_ROOT).as_posix()
                    violations.append(f"{location}:{statement.lineno}")

    assert not violations, (
        "Production code must import models from their domain owners; "
        "the compatibility registry is for supported external callers:\n" + "\n".join(violations)
    )

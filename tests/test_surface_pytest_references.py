"""Surface parity declarations can target pytest functions and legacy test methods."""

from __future__ import annotations

import ast
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.surface import CATALOG, _test_exists, parity_issues
from kicad_tooling.hwrepo.surface_models import ToolSurfacesCatalog
from tests.support import SOURCE_ROOT

pytestmark = pytest.mark.architecture


def _contains_parity_marker(node: ast.AST) -> bool:
    return any(
        (isinstance(child, ast.Attribute) and child.attr == "parity_lint")
        or (isinstance(child, ast.Name) and child.id == "parity_lint")
        for child in ast.walk(node)
    )


def _decorators_have_parity_marker(decorators: list[ast.expr]) -> bool:
    return any(_contains_parity_marker(decorator) for decorator in decorators)


def _pytestmark_has_parity_marker(body: list[ast.stmt]) -> bool:
    for node in body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(
                isinstance(target, ast.Name) and target.id == "pytestmark" for target in targets
            ) and _contains_parity_marker(node.value):
                return True
    return False


def _reference_has_parity_marker(reference: str) -> bool:
    parts = reference.split(".")
    for module_end in range(len(parts) - 1, 1, -1):
        path = SOURCE_ROOT.joinpath(*parts[:module_end]).with_suffix(".py")
        if path.is_file():
            break
    else:
        return False

    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    body = tree.body
    marked = _pytestmark_has_parity_marker(body)
    for name in parts[module_end:]:
        target = next(
            (
                node
                for node in body
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == name
            ),
            None,
        )
        if target is None:
            return False
        if isinstance(target, ast.ClassDef):
            marked = marked or _decorators_have_parity_marker(target.decorator_list)
            marked = marked or _pytestmark_has_parity_marker(target.body)
            body = target.body
        else:
            marked = marked or _decorators_have_parity_marker(target.decorator_list)
            body = []
    return marked


def test_surface_parity_resolves_pytest_functions_without_importing_them(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_contract.py").write_text(
        "raise AssertionError('test modules must not be imported')\n"
        "def test_behavior():\n"
        "    assert True\n",
        encoding="utf-8",
    )

    assert _test_exists(tmp_path, "tests.test_contract.test_behavior")
    assert not _test_exists(tmp_path, "tests.test_contract.test_missing")


def test_surface_parity_still_resolves_unittest_methods(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_contract.py").write_text(
        "class ContractTests:\n    def test_behavior(self):\n        assert True\n",
        encoding="utf-8",
    )

    assert _test_exists(tmp_path, "tests.test_contract.ContractTests.test_behavior")


def test_surface_parity_parses_each_referenced_module_once() -> None:
    catalog = read_model(SOURCE_ROOT / CATALOG, ToolSurfacesCatalog)

    with patch("kicad_tooling.hwrepo.surface.ast.parse", wraps=ast.parse) as parse:
        assert not parity_issues(SOURCE_ROOT, catalog.capabilities)

    parsed_paths = tuple(call.kwargs["filename"] for call in parse.call_args_list)
    assert len(parsed_paths) == len(set(parsed_paths))


def test_declared_cli_mcp_parity_tests_have_the_parity_marker() -> None:
    catalog = read_model(SOURCE_ROOT / CATALOG, ToolSurfacesCatalog)
    unmarked = [
        reference
        for mapping in catalog.capabilities
        if mapping.cli and mapping.mcp
        for reference in mapping.parity_tests
        if not _reference_has_parity_marker(reference)
    ]

    assert not unmarked, f"Mark declared cross-surface tests with parity_lint: {unmarked}"


def test_parity_marker_on_one_unittest_method_does_not_mark_its_siblings() -> None:
    assert not _reference_has_parity_marker(
        "tests.test_review_scope_parity.ReviewScopeParityTests."
        "test_invalid_scope_and_mixed_toolchains_fail_before_runner_or_output"
    )

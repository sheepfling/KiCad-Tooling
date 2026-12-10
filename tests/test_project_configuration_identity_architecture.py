"""Guard the source identity model's focused ownership boundary."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import models, product, product_netlist_identity

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_OWNER = _ROOT / "kicad_tooling/hwrepo/project_configuration_identity_models.py"


def _function(path: Path, name: str) -> ast.FunctionDef:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_project_configuration_identity_owner_stays_small_and_domain_independent() -> None:
    source = _OWNER.read_text(encoding="utf-8")
    imports = {
        node.module
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom) and node.module not in {None, "__future__"}
    }

    assert len(source.splitlines()) < 500
    assert imports == {
        "collections.abc",
        "pydantic",
        "typing",
        "model_primitives",
        "source_state_models",
        "types",
    }


def test_project_configuration_identity_is_not_added_to_legacy_model_registry() -> None:
    assert not hasattr(models, "ProjectConfigurationFileIdentity")
    assert not hasattr(models, "ProjectConfigurationIdentity")


def test_native_netlist_identity_reuses_the_captured_project_configuration() -> None:
    product = _function(
        _ROOT / "kicad_tooling/hwrepo/product_netlist_identity.py",
        "check_project_netlist_capture",
    )
    repository_call = next(
        node
        for node in ast.walk(product)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "load_repository"
    )
    assert {keyword.arg: ast.unparse(keyword.value) for keyword in repository_call.keywords}[
        "project_configuration_selection"
    ] == "project_configuration_selection"
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "load_config"
        for node in ast.walk(product)
    )

    native_validation = _function(
        _ROOT / "kicad_tooling/hwrepo/native_project_validation.py",
        "validate_project",
    )
    for operation in ("check_product", "check_project_netlist_capture"):
        call = next(
            node
            for node in ast.walk(native_validation)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == operation
        )
        assert {keyword.arg: ast.unparse(keyword.value) for keyword in call.keywords}[
            "project_configuration_selection"
        ] == "project_configuration_selection"

    for operation in ("check_system_wiring_contract", "check_harness_interface_contract"):
        call = next(
            node
            for node in ast.walk(native_validation)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == operation
        )
        assert {keyword.arg: ast.unparse(keyword.value) for keyword in call.keywords}[
            "project_configuration_selection"
        ] == "project_configuration_selection"

    for operation in ("lint", "check_repository"):
        call = next(
            node
            for node in ast.walk(native_validation)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == operation
        )
        assert {keyword.arg: ast.unparse(keyword.value) for keyword in call.keywords}[
            "project_configuration_selection"
        ] == "project_configuration_selection"


def test_native_netlist_identity_has_a_domain_owner_and_compatible_product_exports() -> None:
    owner_path = _ROOT / "kicad_tooling/hwrepo/product_netlist_identity.py"
    assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500
    assert product.check_project_netlist is product_netlist_identity.check_project_netlist
    assert product.check_project_netlist_capture is (
        product_netlist_identity.check_project_netlist_capture
    )

    for filename in ("native_project_validation.py", "native_evidence.py"):
        tree = ast.parse((_ROOT / "kicad_tooling/hwrepo" / filename).read_text(encoding="utf-8"))
        imports_owner = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "product_netlist_identity"
            and any(alias.name == "check_project_netlist_capture" for alias in node.names)
            for node in ast.walk(tree)
        )
        assert imports_owner, filename

"""Guard the interface catalog model owner and registry compatibility."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import interface_catalog_models, models

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_INTERFACE_MODEL_NAMES = frozenset({"InterfacePin", "InterfaceRecord", "InterfacesCatalog"})


def test_interface_catalog_models_have_a_small_leaf_boundary() -> None:
    path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/interface_catalog_models.py"
    source = path.read_text(encoding="utf-8")
    imported_modules = {
        node.module
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }

    assert len(source.splitlines()) < 500
    assert imported_modules == {"pydantic", "connector_peer_pin_models", "model_primitives"}


def test_production_modules_import_interface_catalog_contracts_from_the_owner() -> None:
    compatibility_registry = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/models.py"
    violations: list[str] = []
    for source_root in (_REPOSITORY_ROOT / "kicad_tooling", _REPOSITORY_ROOT / "scripts"):
        for path in source_root.rglob("*.py"):
            if path == compatibility_registry:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or node.module not in {
                    "models",
                    "hwrepo.models",
                    "kicad_tooling.hwrepo.models",
                }:
                    continue
                imported = _INTERFACE_MODEL_NAMES.intersection(alias.name for alias in node.names)
                if imported:
                    names = ", ".join(sorted(imported))
                    violations.append(
                        f"{path.relative_to(_REPOSITORY_ROOT)}:{node.lineno}: {names}"
                    )

    assert not violations, "Production imports must use interface_catalog_models: " + "; ".join(
        violations
    )


def test_registry_exports_and_interface_catalog_json_remain_compatible() -> None:
    for name in _INTERFACE_MODEL_NAMES:
        assert getattr(models, name) is getattr(interface_catalog_models, name)

    catalog = interface_catalog_models.InterfacesCatalog(
        schema_version="0.1",
        interfaces=(
            interface_catalog_models.InterfaceRecord(
                id="connector-1",
                revision="A",
                pins=(
                    interface_catalog_models.InterfacePin(
                        number="1",
                        signal="VBUS",
                        role="supply",
                        direction="input",
                        voltage_domain="5V",
                        mating="USB-C receptacle",
                        orientation="reversible",
                        mechanical_clearance="2mm",
                    ),
                ),
            ),
        ),
    )

    assert models.InterfacesCatalog.model_validate_json(catalog.model_dump_json()) == catalog
    assert models.InterfacesCatalog.model_json_schema() == (
        interface_catalog_models.InterfacesCatalog.model_json_schema()
    )

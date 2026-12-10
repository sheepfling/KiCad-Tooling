"""Guard 3D contract ownership and compatibility registry exports."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import (
    mcp_3d_models,
    model_population,
    model_population_inputs,
    model_population_plan,
    models,
    three_d_models,
)

pytestmark = pytest.mark.architecture

ROOT = Path(__file__).resolve().parents[1]
DOMAIN_CONTRACTS = (
    "Resolution",
    "InventoryStatus",
    "ExportMode",
    "ExportStatus",
    "SelectedRunner",
    "ThreeDView",
    "THREE_D_VIEWS",
    "DEFAULT_THREE_D_VIEWS",
    "ModelAssignment",
    "FootprintModels",
    "ModelInventoryReport",
    "ThreeDReport",
    "ModelMapAssignment",
    "ModelMap",
    "ModelPopulationReport",
)


def _imported_names(path: Path, module_name: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == module_name
        for alias in node.names
    }


def test_three_d_contracts_have_domain_and_adapter_owners() -> None:
    for name in DOMAIN_CONTRACTS:
        owned = getattr(three_d_models, name)
        assert getattr(models, name) is owned
        if isinstance(owned, type):
            assert owned.__module__ == three_d_models.__name__

    assert models.McpModelMapAssignment is mcp_3d_models.McpModelMapAssignment
    assert mcp_3d_models.McpModelMapAssignment.__module__ == mcp_3d_models.__name__


def test_three_d_model_owners_keep_leaf_dependencies_and_review_size() -> None:
    domain = ROOT / "kicad_tooling/hwrepo/three_d_models.py"
    adapter = ROOT / "kicad_tooling/hwrepo/mcp_3d_models.py"
    assert len(domain.read_text(encoding="utf-8").splitlines()) < 500
    assert len(adapter.read_text(encoding="utf-8").splitlines()) < 500

    domain_imports = _imported_names(domain, "model_primitives")
    assert {"Digest", "Identifier", "RepositoryPath", "StrictModel"} <= domain_imports
    assert "models" not in _imported_names(domain, "models")
    assert {"Digest", "RepositoryPath", "StrictModel"} <= _imported_names(
        adapter, "model_primitives"
    )


def test_production_consumers_do_not_import_three_d_contracts_from_registry() -> None:
    registry_names = set(DOMAIN_CONTRACTS) | {"McpModelMapAssignment"}
    offenders: list[str] = []
    for path in (ROOT / "kicad_tooling").rglob("*.py"):
        if path == ROOT / "kicad_tooling/hwrepo/models.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            imports_registry = (node.module == "models" and node.level > 0) or (
                node.module == "kicad_tooling.hwrepo.models"
            )
            if imports_registry and registry_names.intersection(alias.name for alias in node.names):
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert not offenders

    assert {
        "ModelAssignment",
        "FootprintModels",
        "ModelInventoryReport",
        "Resolution",
    } <= _imported_names(ROOT / "kicad_tooling/hwrepo/model_inventory.py", "three_d_models")
    assert {
        "ModelMap",
        "ModelMapAssignment",
        "ModelPopulationReport",
    } <= _imported_names(ROOT / "kicad_tooling/hwrepo/model_population.py", "three_d_models")
    assert "McpModelMapAssignment" in _imported_names(
        ROOT / "kicad_tooling/hwrepo/mcp_3d_tools.py", "mcp_3d_models"
    )


def test_model_population_routes_use_one_typed_input_capture_owner() -> None:
    owner_path = Path(model_population_inputs.__file__ or "")
    plan_path = Path(model_population_plan.__file__ or "")
    consumer_path = Path(model_population.__file__ or "")
    owner_source = owner_path.read_text(encoding="utf-8")
    plan_source = plan_path.read_text(encoding="utf-8")
    consumer_source = consumer_path.read_text(encoding="utf-8")

    assert len(owner_source.splitlines()) < 500
    assert len(plan_source.splitlines()) < 500
    assert "ModelPopulationInputs" in _imported_names(consumer_path, "model_population_inputs")
    assert "capture_model_population_assets" in _imported_names(
        plan_path, "model_population_inputs"
    )
    assert model_population.ModelPopulationInputs is model_population_inputs.ModelPopulationInputs
    assert model_population_inputs.ModelPopulationInputs.__module__ == (
        model_population_inputs.__name__
    )
    assert "capture_project_configuration_by_id" in _imported_names(
        owner_path, "project_configuration_sources"
    )
    assert "capture_model_inventory_source" in _imported_names(owner_path, "model_inventory")
    assert "read_catalog_document" in _imported_names(owner_path, "catalog_source_documents")
    assert "prepare_model_population_plan" in _imported_names(
        consumer_path, "model_population_plan"
    )
    assert "def _board_edits" in plan_source
    assert model_population_plan.ModelPopulationPlan.__module__ == model_population_plan.__name__
    assert "load_registry" not in consumer_source
    assert "load_config" not in consumer_source
    assert "def _board_edits" not in consumer_source

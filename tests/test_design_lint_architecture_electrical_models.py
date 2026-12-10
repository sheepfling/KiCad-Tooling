"""Keep grounding and pin-connectivity contracts in electrical-theme owners."""

from __future__ import annotations

import ast
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo import grounding_models, pin_connectivity_models
from kicad_tooling.hwrepo import models as shared_models
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.architecture,
]

MODEL_OWNERS = MappingProxyType(
    {
        "grounding_models.py": (
            grounding_models,
            ("GroundDomain", "GroundingAnalysis"),
        ),
        "pin_connectivity_models.py": (
            pin_connectivity_models,
            ("PinRelationshipRule", "PinConnectivityAnalysis"),
        ),
    }
)


def test_electrical_contract_types_have_theme_owners_and_compatible_exports() -> None:
    registry_path = REPO_ROOT / "kicad_tooling/hwrepo/models.py"
    registry_tree = ast.parse(registry_path.read_text(encoding="utf-8"))
    registry_classes = {node.name for node in registry_tree.body if isinstance(node, ast.ClassDef)}

    for module_name, (owner, names) in MODEL_OWNERS.items():
        owner_path = REPO_ROOT / "kicad_tooling/hwrepo" / module_name
        owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
        owner_classes = {node.name for node in owner_tree.body if isinstance(node, ast.ClassDef)}
        assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
        assert set(names) <= owner_classes
        assert not (set(names) & registry_classes)
        for name in names:
            assert getattr(shared_models, name) is getattr(owner, name)


def test_internal_electrical_services_import_contracts_from_theme_owners() -> None:
    moved_names = {
        "GroundDomain",
        "GroundingAnalysis",
        "PinRelationshipRule",
        "PinConnectivityAnalysis",
    }
    registry = REPO_ROOT / "kicad_tooling/hwrepo/models.py"
    legacy_imports: list[str] = []

    for source in sorted((REPO_ROOT / "kicad_tooling").rglob("*.py")):
        if source == registry:
            continue
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module is not None
                and (node.module == "models" or node.module.endswith(".models"))
            ):
                legacy_imports.extend(
                    f"{source.relative_to(REPO_ROOT).as_posix()}:{alias.name}"
                    for alias in node.names
                    if alias.name in moved_names
                )

    assert not legacy_imports, (
        "Internal electrical services should import grounding and pin-connectivity "
        f"contracts from their theme owners: {legacy_imports}"
    )


def test_return_pin_coverage_checks_stay_in_the_grounding_owner() -> None:
    owner_path = REPO_ROOT / "kicad_tooling/hwrepo/grounding_return_pin_coverage.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    owner_functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert {
        "grounding_return_pin_coverage_check",
        "grounding_return_component_pin_role_check",
    } <= owner_functions


def test_connector_return_coverage_has_a_focused_grounding_owner() -> None:
    owner_path = REPO_ROOT / "kicad_tooling/hwrepo/grounding_connector_return_coverage.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    owner_functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert {
        "source_bound_grounding_checks",
        "source_bound_grounding_connector_return_coverage_check",
        "grounding_connector_return_coverage_check",
    } <= owner_functions


def test_connector_return_coverage_is_bound_in_live_and_retained_reports() -> None:
    live_path = REPO_ROOT / "kicad_tooling/hwrepo/electrical_runner.py"
    retained_path = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_contract_checks.py"
    live_tree = ast.parse(live_path.read_text(encoding="utf-8"))
    retained_tree = ast.parse(retained_path.read_text(encoding="utf-8"))
    live_calls = {
        node.func.id
        for node in ast.walk(live_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    retained_calls = {
        node.func.id
        for node in ast.walk(retained_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }

    assert "source_bound_grounding_checks" in live_calls
    assert "source_bound_grounding_connector_return_coverage_check" in retained_calls


def test_pin_connectivity_coverage_has_a_bounded_electrical_owner() -> None:
    owner_path = REPO_ROOT / "kicad_tooling/hwrepo/pin_connectivity_coverage.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    owner_functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert {
        "source_bound_connector_pin_connectivity_coverage_check",
        "connector_pin_connectivity_coverage_check",
    } <= owner_functions

    for relative_path in ("electrical_runner.py", "electrical_netlist_contract_replay.py"):
        source = REPO_ROOT / "kicad_tooling/hwrepo" / relative_path
        source_tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "pin_connectivity_coverage"
            and any(
                alias.name == "source_bound_connector_pin_connectivity_coverage_check"
                for alias in node.names
            )
            for node in ast.walk(source_tree)
        ), f"{source.name} must delegate to the pin-connectivity coverage owner"


def test_connector_coverage_source_is_shared_by_electrical_theme_owners() -> None:
    owner_path = REPO_ROOT / "kicad_tooling/hwrepo/connector_coverage_source.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    owner_functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    assert "connector_coverage_from_project" in owner_functions

    consumers = (
        "grounding_connector_return_coverage.py",
        "pin_connectivity_coverage.py",
        "power_connectivity_coverage.py",
    )
    for filename in consumers:
        source = REPO_ROOT / "kicad_tooling/hwrepo" / filename
        source_tree = ast.parse(source.read_text(encoding="utf-8"), filename=source.name)
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "connector_coverage_source"
            and any(alias.name == "connector_coverage_from_project" for alias in node.names)
            for node in ast.walk(source_tree)
        ), f"{source.name} must reuse the canonical connector coverage source adapter"

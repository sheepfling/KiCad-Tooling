"""Keep contract coaching bound to one captured project configuration."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

REPOSITORY_ROOT = Path(__file__).parents[1]
SOURCE = REPOSITORY_ROOT / "kicad_tooling/hwrepo/contract_coach.py"


def test_summary_inspection_binds_and_rechecks_captured_toolchain_catalog() -> None:
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=SOURCE.name)
    inspect_summary = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "inspect_summary"
    )
    calls = [node for node in ast.walk(inspect_summary) if isinstance(node, ast.Call)]

    captures = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "capture_project_configuration_by_id"
    ]
    bindings = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "validate_native_summary_binding"
    ]
    freshness_checks = [
        node
        for node in calls
        if isinstance(node.func, ast.Attribute) and node.func.attr == "require_current"
    ]
    context_resolutions = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "resolve_electrical_project_context"
    ]

    assert len(captures) == 1
    assert len(bindings) == 1
    assert len(bindings[0].args) == 4
    catalog_source = bindings[0].args[3]
    assert isinstance(catalog_source, ast.Attribute)
    assert catalog_source.attr == "toolchains_catalog_source"
    assert isinstance(catalog_source.value, ast.Name)
    assert catalog_source.value.id == "configuration_sources"
    assert len(freshness_checks) == 1
    assert isinstance(freshness_checks[0].func, ast.Attribute)
    assert isinstance(freshness_checks[0].func.value, ast.Name)
    assert freshness_checks[0].func.value.id == "configuration_sources"
    assert len(context_resolutions) == 1
    config_document = next(
        keyword.value
        for keyword in context_resolutions[0].keywords
        if keyword.arg == "project_config_document"
    )
    assert isinstance(config_document, ast.Attribute)
    assert config_document.attr == "config_document"
    assert isinstance(config_document.value, ast.Name)
    assert config_document.value.id == "configuration_sources"

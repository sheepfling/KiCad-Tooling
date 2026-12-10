"""Guard project configuration identity across cross-probe admission."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

_SOURCE = Path(__file__).parents[1] / "kicad_tooling/hwrepo/cross_probe_admission.py"


def test_cross_probe_admission_retains_one_typed_configuration_capture() -> None:
    tree = ast.parse(_SOURCE.read_text(encoding="utf-8"), filename=_SOURCE.name)
    admitted_inputs = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "CrossProbeAdmittedInputs"
    )
    fields = {
        node.target.id: node.annotation
        for node in admitted_inputs.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    assert isinstance(fields["project_configuration_sources"], ast.Name)
    assert fields["project_configuration_sources"].id == "ProjectConfigurationSources"
    assert "project_config_path" not in fields

    admission = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "admit_cross_probe_inputs"
    )
    calls = [node for node in ast.walk(admission) if isinstance(node, ast.Call)]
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
    assert len(captures) == 1
    assert len(bindings) == 1
    catalog_source = bindings[0].args[3]
    assert (
        isinstance(catalog_source, ast.Attribute)
        and catalog_source.attr == "toolchains_catalog_source"
        and isinstance(catalog_source.value, ast.Name)
        and catalog_source.value.id == "project_configuration_sources"
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"load_config", "resolve_project"}
        for node in ast.walk(tree)
    )


def test_cross_probe_revalidation_uses_the_admitted_configuration_capture() -> None:
    tree = ast.parse(_SOURCE.read_text(encoding="utf-8"), filename=_SOURCE.name)
    verify = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify_cross_probe_inputs"
    )
    freshness_calls = [
        node
        for node in ast.walk(verify)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "require_current"
    ]

    assert len(freshness_calls) == 1
    owner = freshness_calls[0].func.value
    assert (
        isinstance(owner, ast.Attribute)
        and owner.attr == "project_configuration_sources"
        and isinstance(owner.value, ast.Name)
        and owner.value.id == "admitted"
    )

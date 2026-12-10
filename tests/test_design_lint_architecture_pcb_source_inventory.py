"""Guard the typed source inventory across the PCB DRC evidence route."""

from __future__ import annotations

import ast
from collections.abc import Mapping
from pathlib import Path
from typing import get_args, get_origin

import pytest

from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.pcb_board_source_binding import pcb_board_source_matches
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.architecture,
]

_ROOT = Path(__file__).parents[1]
_MODULES = (
    "design_lint_pcb_coverage_policy.py",
    "design_lint_pcb_geometry_coverage_policy.py",
    "pcb_board_source_binding.py",
    "pcb_drc_exclusion_review.py",
    "pcb_drc_global_severity_review.py",
    "pcb_drc_source_evidence.py",
    "pcb_drc_source_scan.py",
    "pcb_dru_rule_review.py",
    "pcb_mechanical_edge_clearance.py",
)


def test_source_hash_inventory_names_repository_paths_and_digests() -> None:
    assert get_origin(SourceHashInventory) is Mapping
    assert get_args(SourceHashInventory) == (RepositoryPath, Digest)


def test_pcb_drc_route_uses_the_shared_inventory_type() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    for name in _MODULES:
        path = package / name
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "source_state_models"
            and any(alias.name == "SourceHashInventory" for alias in node.names)
            for node in tree.body
        ), f"{name} must use the shared source inventory owner"
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for argument in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs):
                if argument.arg == "source_hashes":
                    assert isinstance(argument.annotation, ast.Name)
                    assert argument.annotation.id == "SourceHashInventory"


def test_source_bound_drc_admission_uses_the_captured_configuration_and_catalog_identity() -> None:
    path = _ROOT / "kicad_tooling/hwrepo/pcb_drc_source_evidence.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
    evidence = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "source_bound_drc_evidence"
    )
    configuration_argument = next(
        argument
        for argument in evidence.args.args
        if argument.arg == "project_configuration_sources"
    )
    assert isinstance(configuration_argument.annotation, ast.Name)
    assert configuration_argument.annotation.id == "ProjectConfigurationSources"

    calls = [node for node in ast.walk(evidence) if isinstance(node, ast.Call)]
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
    assert len(bindings) == 1
    assert len(freshness_checks) == 2
    catalog_source = bindings[0].args[3]
    assert (
        isinstance(catalog_source, ast.Attribute)
        and catalog_source.attr == "toolchains_catalog_source"
        and isinstance(catalog_source.value, ast.Name)
        and catalog_source.value.id == "project_configuration_sources"
    )


def test_board_binding_keeps_exact_path_and_digest_match_semantics() -> None:
    board_path: RepositoryPath = "projects/controller/controller.kicad_pcb"
    current_digest: Digest = "a" * 64
    stale_digest: Digest = "b" * 64

    assert pcb_board_source_matches(board_path, current_digest, {board_path: current_digest})
    assert not pcb_board_source_matches(board_path, stale_digest, {board_path: current_digest})
    assert not pcb_board_source_matches(board_path, current_digest, {})

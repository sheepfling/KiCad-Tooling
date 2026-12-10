"""Guard assembly-clearance freshness ownership and nested staged publication."""

from __future__ import annotations

import ast
from dataclasses import is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.assembly_clearance import AssemblyClearanceFreshnessEvidence
from kicad_tooling.hwrepo.assembly_clearance_models import AssemblyClearanceReport
from kicad_tooling.hwrepo.assembly_review_models import AssemblyReviewReport
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from kicad_tooling.hwrepo.source_bound_receipt_publication import StagedReceiptDirectory
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_assembly_clearance_freshness_owner_is_frozen_and_typed() -> None:
    assert is_dataclass(AssemblyClearanceFreshnessEvidence)
    assert AssemblyClearanceFreshnessEvidence.__dataclass_params__.frozen
    assert get_type_hints(AssemblyClearanceFreshnessEvidence, include_extras=True) == {
        "root": Path,
        "project_id": str,
        "configuration": ProjectConfigurationSources,
        "source_hashes": SourceHashInventory,
        "board_receipt_path": Path,
        "board_receipt_sha256": str,
        "placement_path": Path,
        "placement_sha256": str,
        "clearance_path": Path,
        "clearance_sha256": str,
        "enclosure_path": Path,
        "assembly_review": AssemblyReviewReport,
        "report": AssemblyClearanceReport,
        "publication": StagedReceiptDirectory,
    }
    assert get_type_hints(AssemblyClearanceFreshnessEvidence.verify)["return"] is type(None)


def test_clearance_builder_stages_and_verifies_both_receipt_levels() -> None:
    source = _ROOT / "kicad_tooling/hwrepo/assembly_clearance.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "build_assembly_clearance"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "receipt_directory_path",
        "build_assembly_review",
        "staged_source_bound_receipt_from_factory",
        "AssemblyClearanceFreshnessEvidence",
        "model_json_bytes",
    } <= calls
    assert "receipt_directory" not in calls

    evidence = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "AssemblyClearanceFreshnessEvidence"
    )
    verifier = next(
        node
        for node in evidence.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify"
    )
    verified_calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(verifier)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "require_current",
        "hashes",
        "model_json_bytes",
        "render_assembly_clearance",
    } <= verified_calls

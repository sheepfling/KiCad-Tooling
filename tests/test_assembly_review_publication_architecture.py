"""Guard assembly-review freshness ownership and atomic receipt publication."""

from __future__ import annotations

import ast
from dataclasses import is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.assembly_review import (
    AssemblyReviewArtifactBytes,
    AssemblyReviewFreshnessEvidence,
)
from kicad_tooling.hwrepo.assembly_review_models import AssemblyReviewReport
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSources
from kicad_tooling.hwrepo.source_bound_receipt_publication import StagedReceiptDirectory
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_review_freshness_and_artifact_bytes_owners_are_frozen_and_typed() -> None:
    assert is_dataclass(AssemblyReviewArtifactBytes)
    assert AssemblyReviewArtifactBytes.__dataclass_params__.frozen
    assert get_type_hints(AssemblyReviewArtifactBytes, include_extras=True) == {
        "board_glb": bytes,
        "enclosure_glb": bytes | None,
        "viewer_js": bytes,
        "viewer_license": bytes,
    }
    assert is_dataclass(AssemblyReviewFreshnessEvidence)
    assert AssemblyReviewFreshnessEvidence.__dataclass_params__.frozen
    assert get_type_hints(AssemblyReviewFreshnessEvidence, include_extras=True) == {
        "root": Path,
        "project_id": str,
        "configuration": ProjectConfigurationSources,
        "source_hashes": SourceHashInventory,
        "board_receipt_path": Path,
        "board_receipt_sha256": str,
        "board_path": Path,
        "board_sha256": str,
        "placement_path": Path,
        "placement_sha256": str,
        "enclosure_path": Path,
        "enclosure_sha256": str | None,
        "artifact_bytes": AssemblyReviewArtifactBytes,
        "report": AssemblyReviewReport,
        "publication": StagedReceiptDirectory,
    }


def test_review_builder_stages_and_rechecks_the_complete_receipt() -> None:
    source = _ROOT / "kicad_tooling/hwrepo/assembly_review.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "build_assembly_review"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "receipt_directory_path",
        "staged_source_bound_receipt_from_factory",
        "AssemblyReviewFreshnessEvidence",
        "model_json_bytes",
    } <= calls
    assert "receipt_directory" not in calls

    evidence = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "AssemblyReviewFreshnessEvidence"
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
        "digest",
        "model_json_bytes",
        "render_assembly_review",
    } <= verified_calls

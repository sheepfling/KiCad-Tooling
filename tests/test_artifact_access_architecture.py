"""Guard generated artifact ownership and direct capability routes."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import REPO_ROOT

pytestmark = pytest.mark.architecture

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/artifact_access.py"
CONSUMERS = (
    "hwrepo/review_overview_evidence.py",
    "hwrepo/verification_history_verification.py",
    "hwrepo/verification_history_readiness.py",
    "hwrepo/product_revision_bom.py",
)


def test_generated_artifact_capture_has_one_typed_owner() -> None:
    tree = ast.parse(OWNER.read_text(), filename=str(OWNER))
    definitions = {
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    assert {"ArtifactDigestCapture", "capture_artifact_digest"} <= definitions
    model = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ArtifactDigestCapture"
    )
    fields = {
        statement.target.id
        for statement in model.body
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name)
    }
    assert fields == {"repository_path", "sha256", "size_bytes"}


def test_artifact_consumers_import_the_shared_capture_directly() -> None:
    package = REPO_ROOT / "kicad_tooling"
    for relative in CONSUMERS:
        path = package / relative
        tree = ast.parse(path.read_text(), filename=str(path))
        imports = {
            (node.level, node.module, item.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
            for item in node.names
        }
        calls = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert (1, "artifact_access", "capture_artifact_digest") in imports
        assert "capture_artifact_digest" in calls
        assert (
            1,
            "review_overview_evidence",
            "checked_artifact_digest",
        ) not in imports

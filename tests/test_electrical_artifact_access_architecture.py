"""Guard the source-bound electrical artifact owner and its consumers."""

from __future__ import annotations

import ast

import pytest

from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = pytest.mark.architecture

OWNER = REPO_ROOT / "kicad_tooling/hwrepo/electrical_artifact_access.py"
VIEW_PUBLICATION_OWNER = REPO_ROOT / "kicad_tooling/hwrepo/source_bound_receipt_publication.py"
CONSUMERS = (
    "hwrepo/electrical_charts.py",
    "hwrepo/electrical_ac_comparison.py",
    "hwrepo/electrical_evidence.py",
    "hwrepo/electrical_evidence_admission.py",
    "hwrepo/electrical_evidence_closeout.py",
    "hwrepo/electrical_pcb_retained_replay.py",
    "hwrepo/electrical_view_evidence.py",
    "hwrepo/review_overview_simulation_receipt.py",
)
ELECTRICAL_VIEW_CONSUMERS = (
    "hwrepo/connectivity_view.py",
    "hwrepo/grounding_view.py",
    "hwrepo/pcb_return_path_view.py",
    "hwrepo/power_tree_view.py",
)


def test_source_bound_artifact_implementation_has_a_focused_owner() -> None:
    assert line_count(OWNER) < IMPLEMENTATION_MAX_LINES
    definitions = {
        node.name
        for node in ast.parse(OWNER.read_text()).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert {
        "artifact_reference",
        "checked_artifact",
        "checked_artifact_digest",
        "read_electrical_artifact",
        "read_electrical_artifact_model",
        "read_verified_electrical_artifact",
        "read_verified_electrical_model",
        "require_electrical_report_directory",
        "source_receipt",
        "verify_electrical_artifact_inventory",
    } <= definitions


def test_electrical_services_import_source_access_from_its_owner() -> None:
    package = REPO_ROOT / "kicad_tooling"
    for relative in CONSUMERS:
        path = package / relative
        tree = ast.parse(path.read_text(), filename=str(path))
        imports = {
            (node.module, item.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
            for item in node.names
        }
        assert any(module.endswith("electrical_artifact_access") for module, _ in imports)
        assert not any(
            module.endswith("electrical_charts") and name in {"checked_artifact", "source_receipt"}
            for module, name in imports
        )


def test_retained_report_consumers_share_one_directory_identity_contract() -> None:
    package = REPO_ROOT / "kicad_tooling"
    for relative in (
        "hwrepo/electrical_charts.py",
        "hwrepo/electrical_ac_comparison.py",
        "hwrepo/electrical_evidence_admission.py",
        "hwrepo/electrical_view_evidence.py",
    ):
        path = package / relative
        tree = ast.parse(path.read_text(), filename=str(path))
        imports = {
            item.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom)
            and node.module is not None
            and node.module.endswith("electrical_artifact_access")
            for item in node.names
        }
        calls = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert "require_electrical_report_directory" in imports
        assert "require_electrical_report_directory" in calls


def test_electrical_views_use_the_source_bound_publication_owner() -> None:
    assert line_count(VIEW_PUBLICATION_OWNER) < IMPLEMENTATION_MAX_LINES
    owner_tree = ast.parse(VIEW_PUBLICATION_OWNER.read_text())
    owner_definitions = {
        node.name
        for node in owner_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    assert {
        "SourceBoundReceiptEvidence",
        "StagedReceiptDirectory",
        "staged_source_bound_receipt",
    } <= owner_definitions

    package = REPO_ROOT / "kicad_tooling"
    for relative in ELECTRICAL_VIEW_CONSUMERS:
        path = package / relative
        tree = ast.parse(path.read_text(), filename=str(path))
        imports = {
            (node.module, item.name)
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
            for item in node.names
        }
        context_calls = {
            item.context_expr.func.id
            for node in ast.walk(tree)
            if isinstance(node, (ast.With, ast.AsyncWith))
            for item in node.items
            if isinstance(item.context_expr, ast.Call)
            and isinstance(item.context_expr.func, ast.Name)
        }
        assert ("source_bound_receipt_publication", "staged_source_bound_receipt") in imports
        assert "staged_source_bound_receipt" in context_calls
        assert not any(
            module.endswith("contract_coach") and name == "receipt_directory"
            for module, name in imports
        )


def test_review_overview_uses_typed_freshness_evidence_and_staged_publication() -> None:
    package = REPO_ROOT / "kicad_tooling/hwrepo"
    evidence_path = package / "review_overview_freshness.py"
    assert line_count(evidence_path) < IMPLEMENTATION_MAX_LINES
    evidence_tree = ast.parse(evidence_path.read_text(), filename=str(evidence_path))
    evidence_definitions = {
        node.name
        for node in evidence_tree.body
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert {
        "ReviewOverviewFreshnessEvidence",
        "SelectedReviewOverviewReceipt",
    } <= evidence_definitions
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "verify"
        for cls in evidence_tree.body
        if isinstance(cls, ast.ClassDef) and cls.name == "ReviewOverviewFreshnessEvidence"
        for node in cls.body
    )

    builder = ast.parse((package / "review_overview.py").read_text())
    imports = {
        (node.module, item.name)
        for node in ast.walk(builder)
        if isinstance(node, ast.ImportFrom) and node.module is not None
        for item in node.names
    }
    assert (
        "source_bound_receipt_publication",
        "staged_source_bound_receipt",
    ) in imports
    assert ("review_overview_freshness", "ReviewOverviewFreshnessEvidence") in imports
    assert any(
        isinstance(node, ast.With)
        and any(
            isinstance(item.context_expr, ast.Call)
            and isinstance(item.context_expr.func, ast.Name)
            and item.context_expr.func.id == "staged_source_bound_receipt"
            for item in node.items
        )
        for node in ast.walk(builder)
    )


def test_findings_view_uses_typed_freshness_evidence_and_staged_publication() -> None:
    package = REPO_ROOT / "kicad_tooling/hwrepo"
    evidence_path = package / "findings_view_freshness.py"
    assert line_count(evidence_path) < IMPLEMENTATION_MAX_LINES
    evidence_tree = ast.parse(evidence_path.read_text(), filename=str(evidence_path))
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "FindingsViewFreshnessEvidence"
        for node in evidence_tree.body
    )
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "verify"
        for cls in evidence_tree.body
        if isinstance(cls, ast.ClassDef) and cls.name == "FindingsViewFreshnessEvidence"
        for node in cls.body
    )

    builder = ast.parse((package / "findings_view.py").read_text())
    imports = {
        (node.module, item.name)
        for node in ast.walk(builder)
        if isinstance(node, ast.ImportFrom) and node.module is not None
        for item in node.names
    }
    assert ("source_bound_receipt_publication", "staged_source_bound_receipt") in imports
    assert ("findings_view_freshness", "FindingsViewFreshnessEvidence") in imports
    assert any(
        isinstance(node, ast.With)
        and any(
            isinstance(item.context_expr, ast.Call)
            and isinstance(item.context_expr.func, ast.Name)
            and item.context_expr.func.id == "staged_source_bound_receipt"
            for item in node.items
        )
        for node in ast.walk(builder)
    )

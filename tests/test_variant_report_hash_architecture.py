"""Keep variant reports' source and artifact hashes on the shared owner."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import cross_probe_models, variant_parts_review_models
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

_ROOT = Path(__file__).parents[1]


def test_variant_report_hash_fields_use_the_shared_serialized_contract() -> None:
    for model in (
        cross_probe_models.CrossProbeReport,
        variant_parts_review_models.VariantPartsReviewReport,
    ):
        fields = get_type_hints(model, include_extras=True)
        assert fields["source_hashes"] == SerializedPathDigestInventory
        assert fields["variant_evidence_sha256"] == SerializedPathDigestInventory
        assert fields["artifacts_sha256"] == SerializedPathDigestInventory


def test_variant_report_models_delegate_to_the_shared_freezer() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    for filename, model_name in (
        ("cross_probe_models.py", "CrossProbeReport"),
        ("variant_parts_review_models.py", "VariantPartsReviewReport"),
    ):
        path = package / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "source_state_models"
            and any(
                alias.name == "freeze_variant_source_artifact_hash_indexes" for alias in node.names
            )
            for node in tree.body
        ), f"{filename} must import the shared variant hash freezer"
        model = next(
            node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == model_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "freeze_variant_source_artifact_hash_indexes"
            for method in model.body
            if isinstance(method, ast.FunctionDef)
            for node in ast.walk(method)
        ), f"{model_name} must delegate hash freezing to its shared owner"


def test_variant_report_builders_freeze_model_copy_artifact_indexes() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    for filename, function_name in (
        ("cross_probe.py", "build_cross_probe_request"),
        ("variant_parts_review_evidence.py", "publish_variant_parts_review"),
    ):
        path = package / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "source_state_models"
            and any(alias.name == "freeze_path_digest_inventory" for alias in node.names)
            for node in tree.body
        ), f"{filename} must use the shared digest inventory freezer"
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "freeze_path_digest_inventory"
            for node in ast.walk(function)
        ), f"{function_name} must freeze its artifact index before model_copy"


def test_variant_review_and_csv_owners_stay_within_review_limits() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    for filename in (
        "variant_parts_review.py",
        "variant_parts_review_evidence.py",
        "variant_parts_population.py",
        "purchasing.py",
        "purchasing_review_csv.py",
    ):
        line_count = len((package / filename).read_text(encoding="utf-8").splitlines())
        assert line_count < 500, f"{filename} exceeds the 500-line review limit"


def test_purchasing_csv_writer_has_one_internal_owner() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    purchasing_tree = ast.parse(
        (package / "purchasing.py").read_text(encoding="utf-8"),
        filename="purchasing.py",
    )
    assert not any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name in {"review_csv_contents", "review_csv_text", "write_csvs"}
        for node in purchasing_tree.body
    )
    workflow_tree = ast.parse(
        (package / "parts_workflow.py").read_text(encoding="utf-8"),
        filename="parts_workflow.py",
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "purchasing_review_csv"
        and any(alias.name == "write_csvs" for alias in node.names)
        for node in workflow_tree.body
    )

"""Keep the assembly viewer's generated JSON boundary explicitly typed."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import assembly_clearance_models, assembly_review_models
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

REPOSITORY_ROOT = Path(__file__).parents[1]


def test_assembly_viewer_json_payload_has_named_fields_and_no_opaque_object_map() -> None:
    path = REPOSITORY_ROOT / "kicad_tooling/hwrepo/assembly_review_html.py"
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    config = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "AssemblyViewerConfig"
    )
    fields = {
        statement.target.id
        for statement in config.body
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name)
    }

    assert fields == {
        "board_unit",
        "enclosure_unit",
        "translation_mm",
        "rotation_xyzw",
    }
    assert "config: dict[str, object]" not in source
    assert 'json.dumps(config, separators=(",", ":"))' in source


def test_assembly_reports_use_the_shared_serialized_hash_contract() -> None:
    for model in (
        assembly_review_models.AssemblyReviewReport,
        assembly_clearance_models.AssemblyClearanceReport,
    ):
        fields = get_type_hints(model, include_extras=True)
        assert fields["source_hashes"] == SerializedPathDigestInventory
        assert fields["artifacts_sha256"] == SerializedPathDigestInventory


def test_assembly_report_models_and_builders_use_shared_hash_owners() -> None:
    package = REPOSITORY_ROOT / "kicad_tooling/hwrepo"
    for filename, model_name, builder_name in (
        ("assembly_review_models.py", "AssemblyReviewReport", "build_assembly_review"),
        (
            "assembly_clearance_models.py",
            "AssemblyClearanceReport",
            "build_assembly_clearance",
        ),
    ):
        model_path = package / filename
        model_tree = ast.parse(
            model_path.read_text(encoding="utf-8"), filename=model_path.as_posix()
        )
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "source_state_models"
            and any(alias.name == "freeze_source_artifact_hash_indexes" for alias in node.names)
            for node in model_tree.body
        )
        model = next(
            node
            for node in model_tree.body
            if isinstance(node, ast.ClassDef) and node.name == model_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "freeze_source_artifact_hash_indexes"
            for method in model.body
            if isinstance(method, ast.FunctionDef)
            for node in ast.walk(method)
        )

        builder_path = package / filename.removesuffix("_models.py")
        builder_path = builder_path.with_suffix(".py")
        builder_tree = ast.parse(
            builder_path.read_text(encoding="utf-8"), filename=builder_path.as_posix()
        )
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "source_state_models"
            and any(alias.name == "freeze_path_digest_inventory" for alias in node.names)
            for node in builder_tree.body
        )
        builder = next(
            node
            for node in builder_tree.body
            if isinstance(node, ast.FunctionDef) and node.name == builder_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "freeze_path_digest_inventory"
            for node in ast.walk(builder)
        )


def test_assembly_routes_revalidate_and_share_project_configuration_capture() -> None:
    package = REPOSITORY_ROOT / "kicad_tooling/hwrepo"
    functions: dict[str, ast.FunctionDef] = {}
    for filename in ("assembly_review.py", "assembly_clearance.py"):
        path = package / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        builder_name = (
            "build_assembly_review"
            if filename == "assembly_review.py"
            else "build_assembly_clearance"
        )
        builder = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == builder_name
        )
        functions[builder_name] = builder
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "require_current"
            for node in ast.walk(builder)
        )

    review = functions["build_assembly_review"]
    assert any(
        argument.arg == "project_configuration_sources"
        for argument in (*review.args.posonlyargs, *review.args.args, *review.args.kwonlyargs)
    )
    clearance = functions["build_assembly_clearance"]
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "capture_project_configuration_by_id"
        for node in ast.walk(clearance)
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "build_assembly_review"
        and any(keyword.arg == "project_configuration_sources" for keyword in node.keywords)
        for node in ast.walk(clearance)
    )

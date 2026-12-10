"""Keep release preparation requests and surface routes capability-owned."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import models, release_operation_models
from kicad_tooling.hwrepo.release_contract_models import EvidenceFile
from kicad_tooling.hwrepo.source_state_models import SourceState

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def _tree(path: str) -> ast.Module:
    return ast.parse((_ROOT / path).read_text(encoding="utf-8"))


def _function(tree: ast.Module, name: str) -> ast.FunctionDef | ast.AsyncFunctionDef:
    return next(
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    )


def _called_names(function: ast.AST) -> set[str]:
    return {
        call.func.id if isinstance(call.func, ast.Name) else call.func.attr
        for call in ast.walk(function)
        if isinstance(call, ast.Call) and isinstance(call.func, (ast.Name, ast.Attribute))
    }


def test_release_preparation_request_has_one_operation_model_owner() -> None:
    owner = Path(release_operation_models.__file__)
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert release_operation_models.ReleasePreparationRequest.model_config.get("frozen") is True
    assert release_operation_models.ReleasePreparationRequest.model_config.get("extra") == "forbid"
    assert not hasattr(models, "ReleasePreparationRequest")
    assert (
        release_operation_models.ReleasePreparationFailureReceipt.model_config.get("frozen") is True
    )
    assert (
        release_operation_models.ReleasePreparationFailureReceipt.model_config.get("extra")
        == "forbid"
    )
    assert not hasattr(models, "ReleasePreparationFailureReceipt")


def test_preparation_failure_receipt_binds_source_and_retained_output_digests() -> None:
    receipt_type = release_operation_models.ReleasePreparationFailureReceipt
    request = release_operation_models.ReleasePreparationRequest(
        release_id="candidate-error",
        project_ids=("controller",),
        expected_source_commit="a" * 40,
    )
    receipt = receipt_type(
        release_id="candidate-error",
        request=request,
        selected_project_ids=("controller",),
        source=SourceState(commit="a" * 40, clean=True),
        output="build/releases/candidate-error",
        failure="ValueError: native check failed",
        retained_outputs=(
            EvidenceFile(
                path="build/releases/candidate-error/native/controller/command.json",
                sha256="b" * 64,
            ),
        ),
        retained_output_inventory_complete=True,
        retained_output_inventory_stable=True,
    )

    restored = receipt_type.model_validate_json(receipt.model_dump_json())
    assert restored == receipt
    assert restored.status == "ERROR"
    assert restored.source.commit == "a" * 40
    assert restored.schema_version == "3"
    assert restored.request is not None
    assert restored.request == request
    assert restored.selected_project_ids == ("controller",)
    assert restored.retained_outputs[0].sha256 == "b" * 64

    legacy = receipt.model_dump(mode="json")
    legacy["schema_version"] = "1"
    legacy.pop("request")
    legacy.pop("selected_project_ids")
    legacy["retained_output_inventory_stable"] = None
    legacy_receipt = receipt_type.model_validate_json(json.dumps(legacy))
    assert legacy_receipt.request is None
    assert legacy_receipt.selected_project_ids is None
    assert legacy_receipt.retained_output_inventory_stable is None

    version_two = receipt.model_dump(mode="json")
    version_two["schema_version"] = "2"
    version_two["retained_output_inventory_stable"] = None
    version_two_receipt = receipt_type.model_validate_json(json.dumps(version_two))
    assert version_two_receipt.request == request
    assert version_two_receipt.retained_output_inventory_stable is None

    missing_scope = version_two.copy()
    missing_scope.pop("request")
    with pytest.raises(ValueError, match="v2 requires its request and selected projects"):
        receipt_type.model_validate_json(json.dumps(missing_scope))

    missing_stability = receipt.model_dump(mode="json")
    missing_stability.pop("retained_output_inventory_stable")
    with pytest.raises(ValueError, match="v3 requires inventory stability"):
        receipt_type.model_validate_json(json.dumps(missing_stability))

    unstable_complete = receipt.model_dump(mode="json")
    unstable_complete["retained_output_inventory_stable"] = False
    with pytest.raises(ValueError, match="Unstable retained output inventory cannot be complete"):
        receipt_type.model_validate_json(json.dumps(unstable_complete))

    dirty_source = receipt.model_dump(mode="json")
    dirty_source["source"]["clean"] = False
    with pytest.raises(ValueError, match="captured clean source"):
        receipt_type.model_validate_json(json.dumps(dirty_source))

    foreign_output = receipt.model_dump(mode="json")
    foreign_output["output"] = "build/releases/other-candidate"
    with pytest.raises(ValueError, match="match its release ID"):
        receipt_type.model_validate_json(json.dumps(foreign_output))

    mismatched_request = receipt.model_dump(mode="json")
    mismatched_request["request"]["release_id"] = "other-candidate"
    with pytest.raises(ValueError, match="request must match its release ID"):
        receipt_type.model_validate_json(json.dumps(mismatched_request))

    omitted_requested_project = receipt.model_dump(mode="json")
    omitted_requested_project["selected_project_ids"] = ["raspberry-pi-status-led"]
    with pytest.raises(ValueError, match="selected scope omits a requested project"):
        receipt_type.model_validate_json(json.dumps(omitted_requested_project))


def test_mcp_release_operations_have_a_release_owned_workflow_module() -> None:
    owner_path = _ROOT / "kicad_tooling/hwrepo/mcp_release_workflow.py"
    owner_tree = _tree("kicad_tooling/hwrepo/mcp_release_workflow.py")
    owner_functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}
    release_operations = {
        "selected_cli",
        "clean_source",
        "captured_command",
        "export_project",
        "prepare_review_scope",
        "prepare_review",
        "check_release",
        "package_release",
        "verify_package",
        "restore_package",
    }
    assert release_operations <= owner_functions
    assert len(owner_path.read_text(encoding="utf-8").splitlines()) < 500

    registration = (_ROOT / "kicad_tooling/hwrepo/mcp_release.py").read_text(encoding="utf-8")
    assert "from . import mcp_release_workflow as workflow" in registration

    facade = _tree("kicad_tooling/hwrepo/mcp_workflow.py")
    facade_exports = {
        alias.name
        for node in facade.body
        if isinstance(node, ast.ImportFrom) and node.module == "mcp_release_workflow"
        for alias in node.names
    }
    assert release_operations <= facade_exports


def test_release_prepare_is_a_compatibility_adapter_to_the_typed_operation() -> None:
    tree = _tree("kicad_tooling/hwrepo/releasing.py")
    adapter = _function(tree, "prepare")
    assert _called_names(adapter) == {"prepare_request", "ReleasePreparationRequest"}
    request_calls = [
        node
        for node in ast.walk(adapter)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ReleasePreparationRequest"
    ]
    assert len(request_calls) == 1
    assert {keyword.arg for keyword in request_calls[0].keywords if keyword.arg is not None} == {
        "release_id",
        "project_ids",
        "variants",
        "release_class",
        "cli",
        "portable",
        "ngspice",
    }


def test_release_preparation_records_partial_output_on_service_failure() -> None:
    tree = _tree("kicad_tooling/hwrepo/releasing.py")
    operation = _function(tree, "prepare_request")
    calls = _called_names(operation)
    assert {"_prepare_request", "_write_preparation_failure_receipt"} <= calls


def test_release_bom_checks_consume_the_retained_export_artifact_source() -> None:
    routes = (
        ("kicad_tooling/hwrepo/release.py", "check"),
        ("kicad_tooling/hwrepo/releasing.py", "_prepare_request"),
    )
    for path, function_name in routes:
        calls = _called_names(_function(_tree(path), function_name))
        assert {
            "verify_exports",
            "capture_release_bom_population",
            "verify_board_population_from_source",
        } <= calls
        assert "verify_board_population" not in calls


@pytest.mark.parametrize(
    ("path", "function_name"),
    (
        ("kicad_tooling/release.py", "main"),
        ("kicad_tooling/hwrepo/mcp_release_workflow.py", "prepare_review_scope"),
    ),
)
def test_cli_and_mcp_construct_the_same_typed_preparation_request(
    path: str, function_name: str
) -> None:
    function = _function(_tree(path), function_name)
    calls = _called_names(function)
    assert "prepare_request" in calls
    assert "ReleasePreparationRequest" in calls
    assert "prepare" not in calls

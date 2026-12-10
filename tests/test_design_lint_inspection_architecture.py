"""Keep design-lint inspection requests typed and shared by the application surfaces."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import design_lint
from kicad_tooling.hwrepo.design_lint_inspection_models import DesignLintInspectionRequest

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint]

REPOSITORY_ROOT = Path(__file__).parents[1]
PACKAGE = REPOSITORY_ROOT / "kicad_tooling"
IMPLEMENTATION_MAX_LINES = 500


def test_inspection_request_has_a_bounded_owner_and_explicit_fields() -> None:
    path = PACKAGE / "hwrepo/design_lint_inspection_models.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    request = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "DesignLintInspectionRequest"
    )
    fields = {
        node.target.id
        for node in request.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }

    assert len(path.read_text(encoding="utf-8").splitlines()) < IMPLEMENTATION_MAX_LINES
    assert fields == {"project_id", "native_summary"}
    with pytest.raises(ValidationError):
        DesignLintInspectionRequest(
            project_id="controller",
            native_summary=Path("summary.json"),
            evaluator="custom",  # type: ignore[call-arg]
        )


def test_legacy_inspection_adapter_builds_the_typed_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[Path, DesignLintInspectionRequest]] = []

    def inspect(root: Path, request: DesignLintInspectionRequest) -> object:
        seen.append((root, request))
        return request

    monkeypatch.setattr(design_lint, "inspect_design_lint_request", inspect)
    root = Path("/checkout")
    native_summary = Path("build/native/summary.json")

    result = design_lint.inspect_summary(root, "controller", native_summary)

    assert result == DesignLintInspectionRequest(
        project_id="controller", native_summary=native_summary
    )
    assert seen == [(root, result)]


@pytest.mark.parametrize(
    ("relative_path", "request_type", "operation"),
    (
        ("design_lint.py", "DesignLintInspectionRequest", "inspect_request"),
        ("hwrepo/mcp_workflow.py", "DesignLintInspectionRequest", "inspect_request"),
        ("verify.py", "ProjectVerificationRequest", "verify_request"),
    ),
)
def test_cli_mcp_and_verify_use_their_shared_typed_operation(
    relative_path: str, request_type: str, operation: str
) -> None:
    source = (PACKAGE / relative_path).read_text(encoding="utf-8")

    assert request_type in source
    assert operation in source


def test_inspection_service_owns_evaluation_without_surface_dependencies() -> None:
    path = PACKAGE / "hwrepo/design_lint_project_inspection.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    imported = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }

    assert "design_lint_evaluator" in imported
    assert "design_lint_evaluation_types" in imported
    assert "design_lint_inspection_models" in imported
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_evaluator"
        and "evaluate_request" in {alias.name for alias in node.names}
        for node in ast.walk(tree)
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "evaluate"
        for node in ast.walk(tree)
    )
    assert (
        sum(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "evaluate_request"
            for node in ast.walk(tree)
        )
        == 2
    )
    assert not any(
        module.endswith((".cli", ".mcp_server", ".ci")) or ".mcp_" in module for module in imported
    )


def test_project_inspection_abort_reporting_has_a_focused_owner() -> None:
    facade = PACKAGE / "hwrepo/design_lint_project_inspection.py"
    owner = PACKAGE / "hwrepo/design_lint_project_inspection_abort_report.py"
    facade_tree = ast.parse(facade.read_text(encoding="utf-8"), filename=facade.name)
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    owner_functions = {node.name for node in owner_tree.body if isinstance(node, ast.FunctionDef)}
    facade_imports = {
        alias.name
        for node in facade_tree.body
        if isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_project_inspection_abort_report"
        for alias in node.names
    }

    assert len(owner.read_text(encoding="utf-8").splitlines()) < IMPLEMENTATION_MAX_LINES
    assert "blocked_report_for_inspection_failure" in owner_functions
    assert {
        "ProjectInspectionAbortReportInput",
        "blocked_report_for_inspection_failure",
    } <= facade_imports


def test_project_inspection_passes_external_protection_into_typed_evaluation() -> None:
    path = PACKAGE / "hwrepo/design_lint_project_inspection.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    request = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "DesignLintEvaluationRequest"
        and any(keyword.arg == "pcb_input_coverage" for keyword in node.keywords)
    )
    external_protection = next(
        keyword for keyword in request.keywords if keyword.arg == "external_protection_coverage"
    )

    assert isinstance(external_protection.value, ast.Name)
    assert external_protection.value.id == "protection_coverage"


def test_project_inspection_routes_one_rule_mode_index_through_capture_and_evaluation() -> None:
    path = PACKAGE / "hwrepo/design_lint_project_inspection.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    inspect_request = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "inspect_design_lint_request"
    )
    calls = [node for node in ast.walk(inspect_request) if isinstance(node, ast.Call)]
    index_constructions = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "DesignLintPolicyIndexes"
    ]
    rule_mode_constructions = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "DesignLintRuleModeIndex"
    ]
    evaluation_requests = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "DesignLintEvaluationRequest"
    ]
    schematic_scans = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "scan_schematic_geometry"
    ]
    pcb_scans = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "scan_pcb_geometry"
    ]
    stm32_scans = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "scan_stm32_pin_maps"
    ]
    mechanical_edge_scans = [
        node
        for node in calls
        if isinstance(node.func, ast.Name)
        and node.func.id == "mechanical_edge_rule_coverage_candidates"
    ]

    assert len(index_constructions) == 1
    assert len(rule_mode_constructions) == 1
    assert len(evaluation_requests) == 2
    assert len(schematic_scans) == 1
    assert len(pcb_scans) == 1
    assert len(stm32_scans) == 1
    assert len(mechanical_edge_scans) == 1
    assert all(
        not any(keyword.arg == "policy_indexes" for keyword in request.keywords)
        for request in evaluation_requests
    )
    assert all(
        any(
            keyword.arg == "project_policy_identity"
            and isinstance(keyword.value, ast.Name)
            and keyword.value.id == "project_policy_identity"
            for keyword in request.keywords
        )
        for request in evaluation_requests
    )
    schematic_rule_modes = next(
        keyword.value for keyword in schematic_scans[0].keywords if keyword.arg == "rule_modes"
    )
    assert isinstance(schematic_rule_modes, ast.Name)
    assert schematic_rule_modes.id == "design_lint_rule_modes"
    evaluation_rule_modes = [
        next(keyword.value for keyword in request.keywords if keyword.arg == "rule_modes")
        for request in evaluation_requests
    ]
    assert all(
        isinstance(mode, ast.Name) and mode.id == schematic_rule_modes.id
        for mode in evaluation_rule_modes
    )
    assert any(
        keyword.arg == "policy_indexes"
        and isinstance(keyword.value, ast.Name)
        and keyword.value.id == "policy_indexes"
        for keyword in pcb_scans[0].keywords
    )
    assert all(
        any(
            keyword.arg == "policy_indexes"
            and isinstance(keyword.value, ast.Name)
            and keyword.value.id == "policy_indexes"
            for keyword in scan.keywords
        )
        for scan in (stm32_scans[0], mechanical_edge_scans[0])
    )
    mechanical_configuration = mechanical_edge_scans[0].args[1]
    assert (
        isinstance(mechanical_configuration, ast.Attribute)
        and mechanical_configuration.attr == "configuration"
        and isinstance(mechanical_configuration.value, ast.Name)
        and mechanical_configuration.value.id == "project_sources"
    )
    pcb_configuration = next(
        keyword.value
        for keyword in pcb_scans[0].keywords
        if keyword.arg == "project_configuration_sources"
    )
    assert (
        isinstance(pcb_configuration, ast.Attribute)
        and pcb_configuration.attr == "configuration"
        and isinstance(pcb_configuration.value, ast.Name)
        and pcb_configuration.value.id == "project_sources"
    )


def test_project_inspection_uses_one_source_snapshot_for_policy_identity() -> None:
    path = PACKAGE / "hwrepo/design_lint_project_inspection.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    inspect_request = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "inspect_design_lint_request"
    )
    calls = [node for node in ast.walk(inspect_request) if isinstance(node, ast.Call)]
    source_captures = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "capture_design_lint_project_sources"
    ]
    source_rechecks = [
        node
        for node in calls
        if isinstance(node.func, ast.Attribute)
        and node.func.attr == "require_current"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "project_sources"
    ]
    identity_assignments = [
        node
        for node in ast.walk(inspect_request)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "project_policy_identity"
            for target in node.targets
        )
    ]
    coach_calls = [
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "inspect_contract_summary"
    ]

    assert len(source_captures) == 1
    assert len(source_rechecks) >= 2
    assert len(identity_assignments) == 1
    assert len(coach_calls) == 1
    assert source_captures[0].lineno < coach_calls[0].lineno
    config_document = next(
        keyword.value
        for keyword in coach_calls[0].keywords
        if keyword.arg == "project_configuration_sources"
    )
    assert isinstance(config_document, ast.Attribute)
    assert config_document.attr == "configuration"
    assert isinstance(config_document.value, ast.Name)
    assert config_document.value.id == "project_sources"
    identity_value = identity_assignments[0].value
    assert isinstance(identity_value, ast.Attribute)
    assert identity_value.attr == "policy_identity"
    assert isinstance(identity_value.value, ast.Name)
    assert identity_value.value.id == "project_sources"
    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "ProjectPolicySourceIdentity"
        for node in calls
    )


def test_project_source_wrapper_reuses_shared_configuration_capture() -> None:
    path = PACKAGE / "hwrepo/design_lint_project_sources.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    owner = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "DesignLintProjectSources"
    )
    annotated_fields = {
        node.target.id
        for node in owner.body
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
    }
    capture = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "capture_design_lint_project_sources"
    )
    freshness = next(
        node
        for node in owner.body
        if isinstance(node, ast.FunctionDef) and node.name == "require_current"
    )
    shared_captures = [
        node
        for node in ast.walk(capture)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "capture_project_configuration_by_id"
    ]
    freshness_checks = [
        node
        for node in ast.walk(freshness)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "require_current"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "configuration"
    ]

    assert annotated_fields == {"configuration", "policy_identity"}
    assert len(shared_captures) == 1
    assert len(freshness_checks) == 1


def test_public_evaluator_adapter_is_not_imported_by_internal_services() -> None:
    facade = PACKAGE / "hwrepo/design_lint.py"
    legacy_importers: list[str] = []

    for path in (PACKAGE / "hwrepo").rglob("*.py"):
        if path == facade:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        if any(
            isinstance(node, ast.ImportFrom)
            and node.module is not None
            and node.module.endswith("design_lint_evaluator")
            and "evaluate" in {alias.name for alias in node.names}
            for node in ast.walk(tree)
        ):
            legacy_importers.append(path.relative_to(PACKAGE).as_posix())

    assert legacy_importers == []


def test_internal_verification_uses_the_project_inspection_owner() -> None:
    expected_modules = {
        "native_project_check.py",
        "project_verification.py",
    }
    observed_modules: set[str] = set()
    legacy_importers: list[str] = []

    for path in (PACKAGE / "hwrepo").rglob("*.py"):
        if path == PACKAGE / "hwrepo/design_lint.py":
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=path.name)
        imports = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module is not None
        }
        if path.name in expected_modules:
            assert "design_lint_project_inspection" in imports
            assert "design_lint_inspection_models" in imports
            assert "inspect_design_lint_request" in source
            observed_modules.add(path.name)
        if any(
            isinstance(node, ast.ImportFrom)
            and (
                (node.level > 0 and node.module == "design_lint")
                or node.module == "kicad_tooling.hwrepo.design_lint"
            )
            for node in ast.walk(tree)
        ):
            legacy_importers.append(path.relative_to(PACKAGE).as_posix())

    assert observed_modules == expected_modules
    assert legacy_importers == []

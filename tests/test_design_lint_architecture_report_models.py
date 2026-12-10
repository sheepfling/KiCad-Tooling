"""Architecture guards for the focused design-lint report model owner."""

from __future__ import annotations

import ast
from dataclasses import fields
from inspect import signature
from pathlib import Path
from typing import get_args, get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    design_lint_connectivity_snapshot_models,
    design_lint_mapped_topology_models,
    design_lint_report_models,
    models,
)
from kicad_tooling.hwrepo.design_lint_catalog_policy_validation import (
    validate_active_rule_overrides,
)
from kicad_tooling.hwrepo.design_lint_report_native_evidence_model import (
    DesignLintReportNativeEvidenceModel,
)
from kicad_tooling.hwrepo.design_lint_report_policy_validation import (
    DesignLintReportPolicyIndex,
    ReportPolicySemanticsValidationInput,
    validate_report_policy_semantics,
)
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

REPOSITORY = Path(__file__).resolve().parents[1]
TOOLING = REPOSITORY / "kicad_tooling"
OWNER = TOOLING / "hwrepo" / "design_lint_report_models.py"


def test_design_lint_report_owner_stays_below_review_limit() -> None:
    assert len(OWNER.read_text(encoding="utf-8").splitlines()) < 500


def test_report_netlist_candidate_replay_has_a_bounded_owner() -> None:
    owner = TOOLING / "hwrepo" / "design_lint_report_source_replay_model.py"
    owner_source = owner.read_text(encoding="utf-8")
    report_source = (TOOLING / "hwrepo" / "design_lint_report_validation_model.py").read_text(
        encoding="utf-8"
    )
    assert len(owner_source.splitlines()) < 500
    assert "def validate_report_source_replay" in owner_source
    assert "validate_report_source_replay(self)" in report_source
    assert (
        "protocol_candidate_source_scan" in design_lint_report_models.DesignLintReport.model_fields
    )


def test_native_netlist_report_validation_has_a_bounded_owner() -> None:
    owner = TOOLING / "hwrepo" / "design_lint_report_native_evidence_model.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert issubclass(
        design_lint_report_models.DesignLintReport, DesignLintReportNativeEvidenceModel
    )
    assert hasattr(DesignLintReportNativeEvidenceModel, "native_netlist_evidence_is_bound")


def test_report_policy_semantics_has_a_focused_typed_owner() -> None:
    owner = TOOLING / "hwrepo" / "design_lint_report_policy_validation.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert tuple(signature(validate_report_policy_semantics).parameters) == ("inputs",)
    assert get_type_hints(validate_report_policy_semantics)["inputs"] is (
        ReportPolicySemanticsValidationInput
    )
    assert has_frozen_slots_dataclass(ReportPolicySemanticsValidationInput)
    assert tuple(field.name for field in fields(ReportPolicySemanticsValidationInput)) == (
        "rule_catalog",
        "findings",
        "rule_overrides",
        "stale_ignores",
    )
    assert has_frozen_slots_dataclass(DesignLintReportPolicyIndex)
    assert tuple(field.name for field in fields(DesignLintReportPolicyIndex))[:3] == (
        "rule_catalog",
        "rule_overrides",
        "stale_ignores",
    )

    report_validation = TOOLING / "hwrepo" / "design_lint_report_validation_model.py"
    report_tree = ast.parse(
        report_validation.read_text(encoding="utf-8"), filename=report_validation.as_posix()
    )
    calls = [
        node
        for node in ast.walk(report_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_report_policy_semantics"
    ]
    assert len(calls) == 1
    assert len(calls[0].args) == 1
    assert not calls[0].keywords
    assert isinstance(calls[0].args[0], ast.Call)
    assert isinstance(calls[0].args[0].func, ast.Name)
    assert calls[0].args[0].func.id == "ReportPolicySemanticsValidationInput"
    policy_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.as_posix())
    index_construction = [
        node
        for node in ast.walk(policy_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "DesignLintReportPolicyIndex"
    ]
    assert len(index_construction) == 1


def test_catalog_policy_validation_has_a_shared_typed_owner() -> None:
    owner = TOOLING / "hwrepo" / "design_lint_catalog_policy_validation.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert tuple(signature(validate_active_rule_overrides).parameters) == (
        "catalog",
        "overrides",
    )


def test_policy_bound_report_routes_preserve_the_override_projection() -> None:
    routes = (
        TOOLING / "hwrepo" / "design_lint_evaluation_preparation.py",
        TOOLING / "hwrepo" / "design_lint_evaluation_report_inputs.py",
        TOOLING / "hwrepo" / "design_lint_missing_evidence.py",
        TOOLING / "hwrepo" / "design_lint_project_inspection_abort_report.py",
    )
    for path in routes:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        report_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "DesignLintReport"
            and any(keyword.arg == "policy_sha256" for keyword in node.keywords)
        ]
        assert report_calls, f"Expected policy-bound report construction in {path.name}"
        assert all(
            any(keyword.arg == "rule_overrides" for keyword in node.keywords)
            for node in report_calls
        ), f"A policy-bound report constructor omits overrides in {path.name}"


def test_internal_services_import_report_from_its_owner() -> None:
    legacy_imports: list[str] = []
    for path in TOOLING.rglob("*.py"):
        if path == TOOLING / "hwrepo" / "models.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            is_compatibility_registry = node.module in {"models", "hwrepo.models"} or (
                node.module.endswith(".models") and not node.module.endswith("_models")
            )
            if is_compatibility_registry and any(
                alias.name in {"DesignLintReport", "DesignLintMappedCheckRun"}
                for alias in node.names
            ):
                legacy_imports.append(path.relative_to(REPOSITORY).as_posix())

    assert not legacy_imports, f"Internal services use the compatibility registry: {legacy_imports}"


def test_models_compatibility_export_and_forward_field_use_the_owner() -> None:
    assert models.DesignLintReport is design_lint_report_models.DesignLintReport
    annotation = models.ProjectVerificationReport.model_fields["design_lint"].annotation
    assert design_lint_report_models.DesignLintReport in get_args(annotation)

    model_tree = ast.parse((TOOLING / "hwrepo" / "models.py").read_text(encoding="utf-8"))
    local_report_definitions = [
        node.name
        for node in model_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "DesignLintReport"
    ]
    assert local_report_definitions == []


def test_mapped_topology_execution_model_has_a_focused_owner_and_compatible_export() -> None:
    owner = TOOLING / "hwrepo" / "design_lint_mapped_topology_models.py"
    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert (
        models.DesignLintMappedCheckRun
        is design_lint_mapped_topology_models.DesignLintMappedCheckRun
    )

    model_tree = ast.parse((TOOLING / "hwrepo" / "models.py").read_text(encoding="utf-8"))
    local_model_definitions = [
        node.name
        for node in model_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "DesignLintMappedCheckRun"
    ]
    assert local_model_definitions == []
    assert design_lint_mapped_topology_models.DesignLintMappedCheckRun in get_args(
        design_lint_report_models.DesignLintReport.model_fields["mapped_check_runs"].annotation
    )


def test_connectivity_snapshot_owners_stay_bounded_and_theme_owned() -> None:
    owners = {
        "design_lint_connectivity_snapshot.py",
        "design_lint_connectivity_snapshot_models.py",
    }
    for name in owners:
        path = TOOLING / "hwrepo" / name
        assert len(path.read_text(encoding="utf-8").splitlines()) < 500

    report_source = (TOOLING / "hwrepo" / "design_lint_report_models.py").read_text(
        encoding="utf-8"
    )
    reconciliation_source = (TOOLING / "hwrepo" / "design_lint_reconciliation_models.py").read_text(
        encoding="utf-8"
    )
    assert (
        "from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshot"
        in report_source
    )
    assert "from .design_lint_connectivity_snapshot_models import (" in reconciliation_source
    assert "DesignLintConnectivityChange" in reconciliation_source
    assert design_lint_connectivity_snapshot_models.NativePinMetadata.__module__.endswith(
        "design_lint_connectivity_snapshot_models"
    )
    assert "DesignLintPinMetadataChange" in reconciliation_source

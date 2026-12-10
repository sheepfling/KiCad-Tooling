"""Architecture guards for source-bound report evidence identity."""

from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError, fields, is_dataclass
from inspect import signature
from pathlib import Path
from typing import cast, get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import design_lint_report_models
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    ProjectPolicySourceIdentity,
    ReportSourceIdentityEvidence,
    SourceBoundEvidenceValidationInput,
    validate_source_bound_evidence,
)
from kicad_tooling.hwrepo.design_lint_report_policy_identity import (
    project_policy_identity_from_report_fields,
)
from tests.lint_architecture_support import has_frozen_slots_dataclass

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

REPOSITORY = Path(__file__).resolve().parents[1]
TOOLING = REPOSITORY / "kicad_tooling"
OWNER = TOOLING / "hwrepo" / "design_lint_report_validation_model.py"


def test_report_source_evidence_uses_typed_domain_routes() -> None:
    parameters = signature(validate_source_bound_evidence).parameters
    assert tuple(parameters) == ("inputs",)
    assert get_type_hints(validate_source_bound_evidence)["inputs"] is (
        SourceBoundEvidenceValidationInput
    )

    expected_groups = {
        "source_identity": (
            "project_id",
            "source_hashes",
            "netlist_sha256",
            "connectivity_snapshot",
            "project_policy_identity",
            "native_netlist_evidence",
        ),
        "finding_context": ("findings", "complete", "schema_version"),
        "netlist_coverage": (
            "i2c_address",
            "external_protection",
            "crystal_network",
            "regulator_feedback",
            "signal_divider",
            "rc_filter",
        ),
        "connector_return": ("distribution", "interface_catalog_sha256"),
        "pcb_coverage": (
            "component_inventory",
            "rf_module_antenna",
            "touch_pad_clearance",
            "decoupling",
            "protection_path",
            "track_width",
            "reference_plane",
            "switching_loop",
            "thermal_via",
        ),
        "heuristic_coverage": ("control_input_bias", "i2c_pullup"),
    }
    assert tuple(field.name for field in fields(SourceBoundEvidenceValidationInput)) == (
        "source_identity",
        "finding_context",
        "netlist_coverage",
        "connector_return",
        "pcb_coverage",
        "heuristic_coverage",
        "mapped_check_runs",
        "component_map_identity_required",
        "external_protection_map_identity_required",
        "include_i2c_unmapped_findings",
        "require_i2c_unmapped_scan",
        "same_voltage_power_input_sources",
        "power_path_candidate_source_scan",
        "power_sequence_candidate_source_scan",
        "oscillator_source_scan",
        "led_current_source_scan",
        "connector_scope_singleton",
    )
    input_fields = get_type_hints(SourceBoundEvidenceValidationInput)
    assert input_fields["component_map_identity_required"] is bool
    assert input_fields["external_protection_map_identity_required"] is bool
    for name, expected_fields in expected_groups.items():
        group = input_fields[name]
        assert is_dataclass(group)
        assert tuple(field.name for field in fields(group)) == expected_fields
        assert has_frozen_slots_dataclass(cast(type[object], group))
        assert "__slots__" in group.__dict__

    policy_identity_fields = tuple(field.name for field in fields(ProjectPolicySourceIdentity))
    assert policy_identity_fields == (
        "project_id",
        "project_manifest_sha256",
        "policy_path",
        "policy_sha256",
    )
    assert is_dataclass(ProjectPolicySourceIdentity)
    assert has_frozen_slots_dataclass(ProjectPolicySourceIdentity)
    assert "__slots__" in ProjectPolicySourceIdentity.__dict__


def test_report_manifest_and_policy_identity_stay_one_complete_group() -> None:
    identity = project_policy_identity_from_report_fields(
        project_id="controller",
        project_manifest_sha256="a" * 64,
        policy_path="projects/controller/tests/contract.json",
        policy_sha256="b" * 64,
    )
    assert identity is not None
    with pytest.raises(FrozenInstanceError):
        field_name = "project_id"
        setattr(identity, field_name, "other-project")

    assert identity == ProjectPolicySourceIdentity(
        project_id="controller",
        project_manifest_sha256="a" * 64,
        policy_path="projects/controller/tests/contract.json",
        policy_sha256="b" * 64,
    )
    report_identity = ReportSourceIdentityEvidence(
        project_id="controller",
        source_hashes={},
        netlist_sha256=None,
        connectivity_snapshot=None,
        project_policy_identity=identity,
    )
    assert report_identity.project_policy_identity is identity

    with pytest.raises(ValueError, match="supplied together"):
        project_policy_identity_from_report_fields(
            project_id="controller",
            project_manifest_sha256="a" * 64,
            policy_path=None,
            policy_sha256="b" * 64,
        )
    with pytest.raises(ValueError, match="selected project"):
        ReportSourceIdentityEvidence(
            project_id="other-project",
            source_hashes={},
            netlist_sha256=None,
            connectivity_snapshot=None,
            project_policy_identity=identity,
        )

    with pytest.raises(ValidationError, match="supplied together"):
        design_lint_report_models.DesignLintReport(
            status="BLOCKED",
            project_id="controller",
            project_manifest_sha256="a" * 64,
        )

    report_tree = ast.parse(OWNER.read_text(encoding="utf-8"), filename=OWNER.as_posix())
    calls = [
        node
        for node in ast.walk(report_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "validate_source_bound_evidence"
    ]
    assert len(calls) == 1
    assert len(calls[0].args) == 1
    assert not calls[0].keywords
    assert isinstance(calls[0].args[0], ast.Call)
    assert isinstance(calls[0].args[0].func, ast.Name)
    assert calls[0].args[0].func.id == "SourceBoundEvidenceValidationInput"

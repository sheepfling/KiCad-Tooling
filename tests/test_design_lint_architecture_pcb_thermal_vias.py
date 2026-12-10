"""Guard PCB theme ownership and typed native-probe request boundaries."""

from __future__ import annotations

import ast
from dataclasses import fields, is_dataclass
from typing import get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import (
    design_lint_pcb_report,
    design_lint_pcb_thermal_via_report,
    design_lint_policy_models,
    pcb_thermal_via_checks,
    pcb_thermal_via_models,
    pcb_thermal_vias,
    project_models,
)
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_pcb_inputs import (
    PcbCandidateInputs,
    PcbMeasurementCandidateInputs,
    PcbThermalViaCandidateInputs,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count
from tests.pcb_thermal_vias_support import mapping

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_thermal_via_rule_has_one_theme_owned_predicate() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == "pcb.thermal_via_coverage")
    service_path = HWREPO / "pcb_thermal_vias.py"
    service_tree = ast.parse(service_path.read_text(encoding="utf-8"))
    service_imports = {
        alias.name
        for node in ast.walk(service_tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    }

    assert rule.theme == "pcb"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/pcb_thermal_vias.py#pcb_thermal_via_entries"
    )
    assert pcb_thermal_vias.pcb_thermal_via_entries.__module__ == pcb_thermal_vias.__name__
    assert "PcbThermalViaMap" in service_imports
    assert "kicad_tooling/hwrepo/pcb_thermal_vias.py#pcb_thermal_via_entries" in (
        rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/pcb_thermal_via_checks.py#assess_pcb_thermal_via_layer_span"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/pcb_thermal_via_checks.py#thermal_via_meets_size_limits"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/pcb_thermal_via_models.py#thermal_via_meets_size_limits"
        not in rule.implementation_refs
    )
    assert (
        pcb_thermal_via_checks.thermal_via_meets_size_limits.__module__
        == pcb_thermal_via_checks.__name__
    )
    assert (
        pcb_thermal_via_checks.assess_pcb_thermal_via_layer_span.__module__
        == pcb_thermal_via_checks.__name__
    )
    assessment = pcb_thermal_via_checks.PcbThermalViaLayerSpanAssessment
    assert is_dataclass(assessment)
    assert assessment.__dataclass_params__.frozen
    assert {item.name for item in fields(assessment)} == {
        "requirement_id",
        "pad",
        "span",
        "qualifying_via_count",
        "center_inside_pad_copper_count",
        "fully_contained_via_count",
        "edge_margin_via_count",
        "has_unmeasured_center_position",
        "has_unmeasured_full_containment",
        "has_unmeasured_edge_clearance",
    }


def test_pcb_report_delegates_thermal_via_projection_to_its_owner() -> None:
    renderer_path = HWREPO / "design_lint_pcb_report.py"
    renderer = ast.parse(renderer_path.read_text(encoding="utf-8"))
    coverage_lines = next(
        node
        for node in renderer.body
        if isinstance(node, ast.FunctionDef) and node.name == "pcb_coverage_report_lines"
    )
    owner_calls = {
        node.func.id
        for node in ast.walk(coverage_lines)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }

    assert "pcb_thermal_via_report_lines" in owner_calls
    assert "assess_pcb_thermal_via_layer_span" not in owner_calls
    assert (
        design_lint_pcb_thermal_via_report.pcb_thermal_via_report_lines.__module__
        == design_lint_pcb_thermal_via_report.__name__
    )
    assert design_lint_pcb_report.pcb_coverage_report_lines.__module__ == (
        design_lint_pcb_report.__name__
    )


def test_thermal_via_policy_uses_theme_models_without_growing_compat_registry() -> None:
    policy_types = get_type_hints(design_lint_policy_models.DesignLintPolicy)
    assert policy_types["pcb_thermal_via_map"] == pcb_thermal_via_models.PcbThermalViaMap | None
    compatibility_text = (HWREPO / "models.py").read_text(encoding="utf-8")
    assert "PcbThermalVia" not in compatibility_text


def test_candidate_input_keeps_thermal_map_and_coverage_together() -> None:
    candidate_fields = get_type_hints(PcbCandidateInputs)
    measurement_fields = get_type_hints(PcbMeasurementCandidateInputs)
    thermal_fields = get_type_hints(PcbThermalViaCandidateInputs)

    assert candidate_fields["measurements"] is PcbMeasurementCandidateInputs
    assert measurement_fields["thermal_via"] is PcbThermalViaCandidateInputs
    assert thermal_fields == {
        "coverage": pcb_thermal_via_models.PcbThermalViaCoverageReport | None,
        "authored_map": pcb_thermal_via_models.PcbThermalViaMap | None,
    }


def test_thermal_via_modules_stay_below_review_ceiling() -> None:
    modules = (
        "pcb_thermal_via_models.py",
        "pcb_thermal_via_checks.py",
        "pcb_thermal_vias.py",
        "design_lint_pcb_thermal_via_report.py",
        "pcb_connectivity_thermal_via_validation.py",
        "design_lint_pcb_thermal_via_candidate_evidence.py",
        "design_lint_pcb_thermal_via_scan.py",
        "native_pcb_probe_access.py.in",
        "native_pcb_probe_touch_clearance.py.in",
        "native_pcb_probe_thermal_vias.py.in",
    )
    assert all(line_count(HWREPO / name) < IMPLEMENTATION_MAX_LINES for name in modules)


@pytest.mark.parametrize(
    ("source_name", "raw_prefix", "reader_name", "expected_shapes"),
    (
        (
            "native_pcb_probe_access.py.in",
            "_RawAccess",
            "read_access_requests",
            {"_RawAccessRequestEnvelope", "_RawAccessProbeRequest"},
        ),
        (
            "native_pcb_probe_touch_clearance.py.in",
            "_RawTouchClearance",
            "read_touch_pad_clearance_requests",
            {"_RawTouchClearanceRequestEnvelope", "_RawTouchClearanceRequest"},
        ),
        (
            "native_pcb_probe_thermal_vias.py.in",
            "_RawThermalViaPadCopper",
            "read_thermal_via_pad_copper_requests",
            {
                "_RawThermalViaPadCopperRequestEnvelope",
                "_RawThermalViaPadCopperRequest",
                "_RawThermalViaPadCopperSpan",
            },
        ),
    ),
)
def test_native_probe_request_parsers_use_named_raw_shapes_without_casts(
    source_name: str,
    raw_prefix: str,
    reader_name: str,
    expected_shapes: set[str],
) -> None:
    source_path = HWREPO / source_name
    module = ast.parse(source_path.read_text(encoding="utf-8"))
    raw_shapes = {
        node.name
        for node in module.body
        if isinstance(node, ast.ClassDef)
        and any(isinstance(base, ast.Name) and base.id == "TypedDict" for base in node.bases)
        and node.name.startswith(raw_prefix)
    }
    assert raw_shapes == expected_shapes

    reader = next(
        node
        for node in module.body
        if isinstance(node, ast.FunctionDef) and node.name == reader_name
    )
    assert not any(
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "cast"
        for node in ast.walk(reader)
    )


def test_thermal_via_maps_require_an_authoritative_pcb_project() -> None:
    policy = design_lint_policy_models.DesignLintPolicy(pcb_thermal_via_map=mapping())
    ignored = project_models.IgnoredChecks(erc=(), drc=())
    schematic_validation = project_models.SchematicValidationContract(
        kind=project_models.ProjectKind.SCHEMATIC,
        expected_ignored_checks=ignored,
    )
    with pytest.raises(ValidationError, match="authoritative PCB project"):
        project_models.ProjectConfig(
            schema_version="1",
            kind=project_models.ProjectKind.SCHEMATIC,
            assurance_profile="development",
            not_for_manufacture=True,
            project_id="synthetic-schematic",
            component_identity=project_models.ComponentIdentity(required=False, part_ids=()),
            toolchain_id="synthetic-kicad-10",
            kicad_version="10.0.5",
            image="example.invalid/kicad:10.0.5",
            project="projects/schematic/schematic.kicad_pro",
            source_roots=("projects/schematic",),
            required_inputs=(),
            validation=schematic_validation,
            design_lint=policy,
        )
    with pytest.raises(ValidationError, match="authoritative PCB project"):
        project_models.ProjectTestContract(
            validation=schematic_validation,
            design_lint=policy,
        )

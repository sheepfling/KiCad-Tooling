"""Keep PCB lint boundaries separated by geometry, routing, and native rules."""

from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError, fields, is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    pcb_return_path_capture,
    pcb_return_path_checks,
    pcb_return_paths,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_pcb_geometry_scan import scan_pcb_geometry
from kicad_tooling.hwrepo.design_lint_pcb_geometry_scan_result import (
    PcbGeometryCoverageReports,
)
from kicad_tooling.hwrepo.design_lint_pcb_layout_coverage import (
    PcbLayoutCoverageModes,
    PcbLayoutCoverageReports,
    layout_coverage_reports,
)
from kicad_tooling.hwrepo.design_lint_pcb_measurement_coverage import (
    PcbMeasurementCoverageModes,
    PcbMeasurementCoverageReports,
    measurement_coverage_reports,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    ProjectConfig,
    ProjectKind,
    SchematicValidationContract,
)
from tests.lint_architecture_support import (
    FACADE_MAX_LINES,
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    REPO_ROOT,
)
from tests.lint_architecture_support import (
    line_count as _line_count,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]

PCB_SWITCHING_LOOP_MODULES = (
    "pcb_switching_loop_geometry.py",
    "pcb_switching_loop_return_plane.py",
    "pcb_switching_loop_route_topology.py",
    "pcb_switching_loop_route_coverage.py",
    "pcb_switching_loop_review.py",
)


PCB_DRC_COVERAGE_MODULES = (
    "pcb_drc_models.py",
    "pcb_drc_rule_parser.py",
    "pcb_drc_rule_coverage.py",
    "pcb_drc_source_evidence.py",
    "pcb_drc_source_scan.py",
)
PCB_RETURN_PATH_MODULES = (
    "pcb_return_path_models.py",
    "pcb_return_path_checks.py",
    "pcb_return_path_capture.py",
)
PCB_SHARED_PAD_MODULES = ("pcb_pad_review.py", "pcb_pad_union_find.py")
# Lower this baseline alongside each registry extraction; never raise it.


def test_pcb_geometry_scan_result_uses_typed_named_coverage_fields() -> None:
    assert is_dataclass(PcbGeometryCoverageReports)
    assert PcbGeometryCoverageReports.__module__ == (
        "kicad_tooling.hwrepo.design_lint_pcb_geometry_scan_result"
    )
    assert "__slots__" in vars(PcbGeometryCoverageReports)
    result_module = HWREPO / "design_lint_pcb_geometry_scan_result.py"
    assert _line_count(result_module) < IMPLEMENTATION_MAX_LINES
    assert tuple(field.name for field in fields(PcbGeometryCoverageReports)) == (
        "decoupling",
        "protection_path",
        "track_width",
        "reference_plane",
        "switching_loop",
        "signal_path",
        "keepout",
        "rf_antenna",
        "touch_pad_clearance",
        "component_inventory",
        "thermal_via",
    )
    hints = get_type_hints(PcbGeometryCoverageReports)

    assert tuple(hints) == tuple(field.name for field in fields(PcbGeometryCoverageReports))
    assert all(isinstance(annotation, type) for annotation in hints.values())


def test_pcb_coverage_phase_services_use_typed_mode_and_report_records() -> None:
    measurement_fields = (
        "decoupling",
        "protection_path",
        "track_width",
        "reference_plane",
        "switching_loop",
        "thermal_via",
    )
    layout_fields = (
        "signal_path",
        "keepout",
        "rf_antenna",
        "touch_pad_clearance",
    )
    service_contracts = (
        (
            measurement_coverage_reports,
            PcbMeasurementCoverageModes,
            PcbMeasurementCoverageReports,
            measurement_fields,
            "kicad_tooling.hwrepo.design_lint_pcb_measurement_coverage",
        ),
        (
            layout_coverage_reports,
            PcbLayoutCoverageModes,
            PcbLayoutCoverageReports,
            layout_fields,
            "kicad_tooling.hwrepo.design_lint_pcb_layout_coverage",
        ),
    )

    for service, modes_type, reports_type, expected_fields, owner in service_contracts:
        assert modes_type.__module__ == owner
        assert reports_type.__module__ == owner
        assert is_dataclass(modes_type) and is_dataclass(reports_type)
        assert modes_type.__dataclass_params__.frozen
        assert reports_type.__dataclass_params__.frozen
        assert "__slots__" in vars(modes_type)
        assert "__slots__" in vars(reports_type)
        assert tuple(field.name for field in fields(modes_type)) == expected_fields
        assert tuple(field.name for field in fields(reports_type)) == expected_fields
        service_hints = get_type_hints(service)
        assert service_hints["rule_modes"] is modes_type
        assert service_hints["return"] is reports_type


def test_pcb_geometry_scan_no_map_result_preserves_not_applicable_inventory(
    tmp_path: Path,
) -> None:
    kind = ProjectKind.SCHEMATIC
    config = ProjectConfig(
        schema_version="1",
        kind=kind,
        assurance_profile="training",
        not_for_manufacture=True,
        project_id="synthetic-schematic",
        component_identity=ComponentIdentity(required=False, part_ids=()),
        toolchain_id="synthetic-kicad-10",
        kicad_version="10.0.5",
        image="example.invalid/kicad:10.0.5",
        project="projects/schematic/schematic.kicad_pro",
        source_roots=("projects/schematic",),
        required_inputs=(),
        validation=SchematicValidationContract(
            kind=kind,
            expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
        ),
    )
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id=config.project_id,
        project_kind=kind,
    )

    result = scan_pcb_geometry(
        tmp_path,
        config,
        coach,
        DesignLintPolicy(),
        tmp_path / "native" / "summary.json",
    )

    assert isinstance(result, PcbGeometryCoverageReports)
    assert result.component_inventory.status == "NOT_APPLICABLE"
    assert result.component_inventory.mode is None
    with pytest.raises(FrozenInstanceError):
        result.__setattr__("component_inventory", result.component_inventory)


def test_pcb_switching_loop_review_stays_split_by_responsibility() -> None:
    facade = HWREPO / "pcb_switching_loops.py"
    modules = [HWREPO / name for name in PCB_SWITCHING_LOOP_MODULES]

    assert _line_count(facade) < FACADE_MAX_LINES
    assert all(path.is_file() for path in modules)
    module_sizes = {path.name: _line_count(path) for path in modules}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= IMPLEMENTATION_MAX_LINES
    }

    assert not oversized, (
        "Keep loop geometry, return-plane evidence, route topology, and review assembly in "
        f"reviewable modules below 500 lines; oversized modules: {oversized}"
    )


def test_pcb_switching_loop_rule_refs_point_to_the_owning_modules() -> None:
    catalog = HWREPO / "design-lint-rules.json"
    text = catalog.read_text(encoding="utf-8")

    assert "kicad_tooling/hwrepo/pcb_switching_loops.py#" not in text
    assert "kicad_tooling/hwrepo/pcb_switching_loop_review.py#pcb_switching_loop_entries" in text
    assert (
        "kicad_tooling/hwrepo/pcb_switching_loop_route_topology.py#resolve_switching_loop_trace_edge"
        in text
    )


def test_pcb_drc_coverage_stays_split_by_responsibility() -> None:
    facade = HWREPO / "pcb_drc_coverage.py"
    modules = [HWREPO / name for name in PCB_DRC_COVERAGE_MODULES]

    assert _line_count(facade) < FACADE_MAX_LINES
    assert all(path.is_file() for path in modules)
    module_sizes = {path.name: _line_count(path) for path in modules}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= IMPLEMENTATION_MAX_LINES
    }

    assert not oversized, (
        "Keep DRC parsing, rule comparison, source evidence, and scan coordination in "
        f"reviewable modules below 500 lines; oversized modules: {oversized}"
    )


def test_pcb_drc_rule_refs_point_to_the_owning_modules() -> None:
    catalog = HWREPO / "design-lint-rules.json"
    text = catalog.read_text(encoding="utf-8")

    assert "kicad_tooling/hwrepo/pcb_drc_coverage.py#" not in text
    assert "kicad_tooling/hwrepo/pcb_drc_rule_coverage.py#compare_native_rules" in text
    assert "kicad_tooling/hwrepo/pcb_drc_rule_coverage.py#compare_native_signal_path_rules" in text


def test_pcb_return_paths_stay_split_between_checks_and_native_capture() -> None:
    facade = HWREPO / "pcb_return_paths.py"
    modules = [HWREPO / name for name in PCB_RETURN_PATH_MODULES]

    assert _line_count(facade) < FACADE_MAX_LINES
    assert all(path.is_file() for path in modules)
    module_sizes = {path.name: _line_count(path) for path in modules}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= IMPLEMENTATION_MAX_LINES
    }

    assert not oversized, (
        "Keep PCB return requirement evaluation separate from native evidence capture, "
        f"with both owners below 500 lines; oversized modules: {oversized}"
    )


def test_pcb_return_path_facade_reexports_the_thematic_owners() -> None:
    assert (
        pcb_return_paths.NativePcbConnectivityCapture
        is pcb_return_path_capture.NativePcbConnectivityCapture
    )
    assert (
        pcb_return_paths.NATIVE_PROBE_SOURCE_PARTS
        == pcb_return_path_capture.NATIVE_PROBE_SOURCE_PARTS
    )
    assert (
        pcb_return_paths.capture_native_pcb_connectivity
        is pcb_return_path_capture.capture_native_pcb_connectivity
    )
    assert (
        pcb_return_paths.capture_native_pcb_connectivity_result
        is pcb_return_path_capture.capture_native_pcb_connectivity_result
    )
    assert (
        pcb_return_paths.native_pcb_command_matches
        is pcb_return_path_capture.native_pcb_command_matches
    )
    assert pcb_return_paths.pcb_return_path_checks is pcb_return_path_checks.pcb_return_path_checks


def test_internal_pcb_return_path_services_import_from_their_owners() -> None:
    facade = HWREPO / "pcb_return_paths.py"
    legacy_imports: list[str] = []
    for module in sorted((REPO_ROOT / "kicad_tooling").rglob("*.py")):
        if module == facade:
            continue
        tree = ast.parse(module.read_text(encoding="utf-8"), filename=str(module))
        if any(
            isinstance(node, ast.ImportFrom)
            and node.module is not None
            and node.module.endswith("pcb_return_paths")
            for node in ast.walk(tree)
        ):
            legacy_imports.append(module.relative_to(REPO_ROOT).as_posix())

    assert not legacy_imports, (
        "Internal PCB services should import from pcb_return_path_checks or "
        f"pcb_return_path_capture, not the compatibility facade: {legacy_imports}"
    )


def test_shared_pcb_pad_services_stay_small_and_are_reused() -> None:
    modules = [HWREPO / name for name in PCB_SHARED_PAD_MODULES]

    assert all(path.is_file() for path in modules)
    oversized = {path.name: _line_count(path) for path in modules if _line_count(path) >= 500}
    assert not oversized, f"Keep shared PCB pad services below 500 lines: {oversized}"

    consumers = (
        HWREPO / "pcb_decoupling.py",
        HWREPO / "pcb_protection_path.py",
        HWREPO / "pcb_return_path_checks.py",
    )
    parsed = {
        path.name: ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for path in consumers
    }
    assert all(
        any(
            isinstance(node, ast.ImportFrom)
            and node.module == "pcb_pad_union_find"
            and any(alias.name == "PcbPadUnionFind" for alias in node.names)
            for node in ast.walk(tree)
        )
        for tree in parsed.values()
    )
    assert all(
        any(
            isinstance(node, ast.ImportFrom)
            and node.module == "pcb_pad_review"
            and any(alias.name == "pcb_pad_endpoint_issues" for alias in node.names)
            for node in ast.walk(tree)
        )
        for name, tree in parsed.items()
        if name != "pcb_return_path_checks.py"
    )
    assert not any(
        isinstance(node, ast.ClassDef) and node.name == "_PadUnion"
        for tree in parsed.values()
        for node in ast.walk(tree)
    )

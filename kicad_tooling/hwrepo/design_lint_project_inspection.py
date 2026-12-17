"""Source-bound project inspection orchestration for design lint."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from .contract_coach import inspect_summary as inspect_contract_summary
from .contracts import read_model, repo_path
from .design_lint_component_coverage import ComponentMapCoverageInputs
from .design_lint_connectivity_snapshot import capture_connectivity_snapshot
from .design_lint_connector_coverage import (
    connector_coverage_from_project,
    external_protection_coverage_from_project,
)
from .design_lint_evaluation_types import DesignLintEvaluationRequest
from .design_lint_evaluator import evaluate_request
from .design_lint_inspection_models import DesignLintInspectionRequest
from .design_lint_pcb_coverage_policy import PcbMappedCoverageInputs
from .design_lint_pcb_geometry_coverage_policy import PcbInputCoverageInputs
from .design_lint_pcb_geometry_scan import scan_pcb_geometry
from .design_lint_peer_evaluation import PeerDesignLintScanInputs
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_project_contexts import (
    control_input_bias_coverage_from_project,
    i2c_pullup_coverage_from_project,
    rs485_peer_reference_context,
    serial_peer_roster_context,
    spi_roster_context,
    usb_c_port_roster_context,
)
from .design_lint_project_contexts import (
    digital_peer_voltage_context as build_digital_peer_voltage_context,
)
from .design_lint_report_models import DesignLintReport
from .design_lint_schematic_coverage import scan_schematic_geometry
from .design_lint_schematic_property_candidates import (
    schematic_property_integrity_candidates,
)
from .design_lint_stm32_coverage import scan_stm32_pin_maps
from .discovery import load_config
from .evidence import digest
from .native_netlist_evidence import (
    capture_native_netlist_evidence,
    native_netlist_evidence_matches,
)
from .native_project_validation_models import ValidationSummary
from .native_summary_binding import validate_native_toolchain
from .pcb_board_thickness_review import board_thickness_candidates
from .pcb_clearance_minimum_review import clearance_minimum_candidates
from .pcb_connection_width_minimum_review import connection_width_minimum_candidates
from .pcb_copper_edge_clearance_minimum_review import copper_edge_clearance_minimum_candidates
from .pcb_copper_hole_clearance_minimum_review import copper_hole_clearance_minimum_candidates
from .pcb_copper_stack_review import copper_stack_candidates
from .pcb_creepage_rule_review import creepage_rule_candidates
from .pcb_drc_exclusion_review import source_bound_pcb_drc_exclusion_candidates
from .pcb_drc_global_severity_review import (
    downgraded_electrical_drc_check_candidates,
    downgraded_miscellaneous_drc_check_candidates,
    downgraded_signal_integrity_drc_check_candidates,
    ignored_core_native_drc_check_candidates,
    ignored_dfm_native_drc_check_candidates,
    ignored_warning_default_native_drc_check_candidates,
    warning_core_native_drc_check_candidates,
    warning_dfm_native_drc_check_candidates,
)
from .pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbDifferentialPairRuleMap,
)
from .pcb_drc_source_scan import scan_source_bound_rule_map
from .pcb_drill_minimum_review import plated_hole_drill_minimum_candidates
from .pcb_dru_rule_review import (
    custom_drc_casefold_rule_name_collision_candidates,
    custom_drc_conflicting_severity_candidates,
    custom_drc_duplicate_rule_name_candidates,
    custom_drc_rule_without_constraint_candidates,
    excluded_custom_drc_rule_candidates,
    ignored_custom_drc_rule_candidates,
    text_variable_custom_drc_rule_candidates,
)
from .pcb_hole_to_hole_clearance_minimum_review import (
    hole_to_hole_clearance_minimum_candidates,
)
from .pcb_mask_expansion_review import mask_expansion_candidates
from .pcb_mechanical_edge_clearance import mechanical_edge_rule_coverage_candidates
from .pcb_microvia_drill_minimum_review import microvia_drill_minimum_candidates
from .pcb_paste_aperture_review import paste_aperture_candidates
from .pcb_paste_margin_review import paste_margin_candidates
from .pcb_paste_ratio_review import paste_ratio_candidates
from .pcb_physical_clearance_rule_review import physical_clearance_rule_candidates
from .pcb_physical_hole_rule_review import physical_hole_clearance_rule_candidates
from .pcb_silkscreen_clearance_minimum_review import (
    silkscreen_clearance_minimum_candidates,
)
from .pcb_silkscreen_text_height_minimum_review import (
    silkscreen_text_height_minimum_candidates,
)
from .pcb_silkscreen_text_thickness_minimum_review import (
    silkscreen_text_thickness_minimum_candidates,
)
from .pcb_solder_mask_web_minimum_review import solder_mask_web_minimum_candidates
from .pcb_thermal_spoke_minimum_review import thermal_spoke_minimum_candidates
from .pcb_track_width_minimum_review import track_width_minimum_candidates
from .pcb_via_annular_width_review import via_annular_width_minimum_candidates
from .pcb_via_diameter_review import via_diameter_minimum_candidates
from .pcb_zone_clearance_review import zone_clearance_candidates
from .pcb_zone_fill_mode_review import zone_fill_mode_candidates
from .pcb_zone_hatch_review import hatch_zone_candidates
from .pcb_zone_island_area_review import zone_island_area_candidates
from .pcb_zone_island_removal_review import zone_island_removal_candidates
from .pcb_zone_pad_connection_review import zone_pad_connection_candidates
from .pcb_zone_priority_review import zone_priority_candidates
from .pcb_zone_thermal_gap_review import zone_thermal_gap_candidates
from .pcb_zone_thermal_width_review import zone_thermal_width_candidates
from .pcb_zone_thickness_review import zone_thickness_candidates
from .project_models import ProjectManifest
from .project_source_hashes import hash_project_sources as hashes
from .schematic_erc_exclusions import schematic_erc_exclusion_candidates
from .schematic_erc_pin_matrix import core_pin_matrix_relaxation_candidates
from .schematic_erc_severity_review import (
    ignored_core_erc_check_candidates,
    warning_core_erc_check_candidates,
)
from .selection import resolve_project


def inspect_design_lint_summary(
    root: Path,
    project_id: str,
    native_summary: Path,
) -> DesignLintReport:
    """Read the exact native source and the current project-owned lint decisions."""
    request = DesignLintInspectionRequest(
        project_id=project_id,
        native_summary=native_summary,
    )
    return inspect_design_lint_request(root, request)


def inspect_design_lint_request(
    root: Path,
    request: DesignLintInspectionRequest,
) -> DesignLintReport:
    """Run source-bound lint from one typed request through the canonical evaluator."""
    project_id = request.project_id
    native_summary = request.native_summary
    root = root.resolve()
    try:
        native_evidence = capture_native_netlist_evidence(native_summary)
    except OSError:
        native_evidence = None
    coach = inspect_contract_summary(root, project_id, native_summary)
    try:
        project = resolve_project(root, project_id)
        manifest_path = repo_path(root, project.config)
        manifest_hash = digest(manifest_path)
        manifest = read_model(manifest_path, ProjectManifest)
        policy_path = repo_path(manifest_path.parent, manifest.checks)
        policy_hash = digest(policy_path)
        config = load_config(root, project.config)
        policy = config.design_lint or DesignLintPolicy()
        if coach.status != "READY_FOR_REVIEW" or coach.observed is None:
            report = evaluate_request(
                DesignLintEvaluationRequest(
                    project_id=project_id,
                    coach=coach,
                    policy=policy,
                    component_map_coverage=ComponentMapCoverageInputs(),
                )
            )
            if digest(manifest_path) != manifest_hash or digest(policy_path) != policy_hash:
                raise ValueError("Project manifest or lint policy changed during inspection")
            return report.model_copy(
                update={
                    "project_manifest_sha256": manifest_hash,
                    "policy_path": policy_path.relative_to(root).as_posix(),
                    "policy_sha256": policy_hash,
                }
            )
        if coach.netlist_sha256 is None:
            raise ValueError("Native netlist hash is unavailable for connectivity snapshot capture")
        if (
            native_evidence is None
            or native_evidence.netlist_sha256 != coach.netlist_sha256
            or not native_netlist_evidence_matches(native_summary, native_evidence)
        ):
            raise ValueError(
                "Native netlist evidence changed while starting design-lint inspection"
            )
        summary_path = (
            native_summary / "summary.json" if native_summary.is_dir() else native_summary
        )
        validate_native_toolchain(read_model(summary_path, ValidationSummary), config)
        if hashes(root, config.source_roots) != coach.source_hashes:
            raise ValueError("Declared source changed while reading design-lint policy")
        mechanical_edge_rule_candidates = mechanical_edge_rule_coverage_candidates(
            root,
            config,
            policy,
            coach.source_hashes,
            native_summary,
        )
        silkscreen_clearance_rule_candidates = silkscreen_clearance_minimum_candidates(
            root,
            config,
            policy,
            coach.source_hashes,
            native_summary,
        )
        pcb_dru_rule_candidates = (
            *mechanical_edge_rule_candidates,
            *silkscreen_clearance_rule_candidates,
            *ignored_custom_drc_rule_candidates(root, config, coach.source_hashes),
            *excluded_custom_drc_rule_candidates(root, config, coach.source_hashes),
            *text_variable_custom_drc_rule_candidates(root, config, coach.source_hashes),
            *custom_drc_rule_without_constraint_candidates(root, config, coach.source_hashes),
            *custom_drc_duplicate_rule_name_candidates(root, config, coach.source_hashes),
            *custom_drc_casefold_rule_name_collision_candidates(root, config, coach.source_hashes),
            *custom_drc_conflicting_severity_candidates(root, config, coach.source_hashes),
        )
        pcb_native_drc_candidates = (
            *copper_stack_candidates(root, config, policy, coach.source_hashes),
            *board_thickness_candidates(root, config, policy, coach.source_hashes),
            *connection_width_minimum_candidates(root, config, policy, coach.source_hashes),
            *thermal_spoke_minimum_candidates(root, config, policy, coach.source_hashes),
            *zone_thickness_candidates(root, config, policy, coach.source_hashes),
            *zone_pad_connection_candidates(root, config, policy, coach.source_hashes),
            *zone_priority_candidates(root, config, policy, coach.source_hashes),
            *zone_island_removal_candidates(root, config, policy, coach.source_hashes),
            *zone_fill_mode_candidates(root, config, policy, coach.source_hashes),
            *zone_island_area_candidates(root, config, policy, coach.source_hashes),
            *zone_clearance_candidates(root, config, policy, coach.source_hashes),
            *hatch_zone_candidates(root, config, policy, coach.source_hashes),
            *zone_thermal_gap_candidates(root, config, policy, coach.source_hashes),
            *zone_thermal_width_candidates(root, config, policy, coach.source_hashes),
            *clearance_minimum_candidates(root, config, policy, coach.source_hashes),
            *copper_edge_clearance_minimum_candidates(root, config, policy, coach.source_hashes),
            *copper_hole_clearance_minimum_candidates(root, config, policy, coach.source_hashes),
            *hole_to_hole_clearance_minimum_candidates(root, config, policy, coach.source_hashes),
            *physical_clearance_rule_candidates(root, config, policy, coach.source_hashes, native_summary),
            *physical_hole_clearance_rule_candidates(root, config, policy, coach.source_hashes, native_summary),
            *creepage_rule_candidates(root, config, policy, coach.source_hashes, native_summary),
            *paste_aperture_candidates(root, config, policy, coach.source_hashes),
            *paste_margin_candidates(root, config, policy, coach.source_hashes),
            *paste_ratio_candidates(root, config, policy, coach.source_hashes),
            *mask_expansion_candidates(root, config, policy, coach.source_hashes),
            *solder_mask_web_minimum_candidates(root, config, policy, coach.source_hashes),
            *silkscreen_text_height_minimum_candidates(root, config, policy, coach.source_hashes),
            *silkscreen_text_thickness_minimum_candidates(
                root, config, policy, coach.source_hashes
            ),
            *plated_hole_drill_minimum_candidates(root, config, policy, coach.source_hashes),
            *microvia_drill_minimum_candidates(root, config, policy, coach.source_hashes),
            *track_width_minimum_candidates(root, config, policy, coach.source_hashes),
            *via_annular_width_minimum_candidates(root, config, policy, coach.source_hashes),
            *via_diameter_minimum_candidates(root, config, policy, coach.source_hashes),
            *ignored_core_native_drc_check_candidates(root, config, coach.source_hashes),
            *ignored_dfm_native_drc_check_candidates(root, config, coach.source_hashes),
            *ignored_warning_default_native_drc_check_candidates(root, config, coach.source_hashes),
            *warning_core_native_drc_check_candidates(root, config, coach.source_hashes),
            *warning_dfm_native_drc_check_candidates(root, config, coach.source_hashes),
            *downgraded_signal_integrity_drc_check_candidates(root, config, coach.source_hashes),
            *downgraded_electrical_drc_check_candidates(root, config, coach.source_hashes),
            *downgraded_miscellaneous_drc_check_candidates(root, config, coach.source_hashes),
            *source_bound_pcb_drc_exclusion_candidates(root, config, coach.source_hashes),
        )
        spi_roster = spi_roster_context(root, config)
        serial_peer_roster = serial_peer_roster_context(root, config)
        rs485_peer_context = rs485_peer_reference_context(root, config)
        digital_peer_voltage_context = build_digital_peer_voltage_context(root, config)
        usb_c_port_roster = usb_c_port_roster_context(root, config)
        geometry_scan, geometry_coverage = scan_schematic_geometry(root, config, coach, policy)
        schematic_property_candidates = schematic_property_integrity_candidates(
            root,
            Path(config.project).with_suffix(".kicad_sch").as_posix(),
            Path(config.project).parent.as_posix() or ".",
            Path(config.project).stem,
            coach.source_hashes,
            coach.netlist_sha256,
            config.kicad_version,
            policy.rules,
            coach.observed,
        )
        erc_settings_candidates = (
            *ignored_core_erc_check_candidates(root, config, coach.source_hashes),
            *warning_core_erc_check_candidates(root, config, coach.source_hashes),
            *schematic_erc_exclusion_candidates(root, config, coach.source_hashes),
            *core_pin_matrix_relaxation_candidates(root, config, coach.source_hashes),
        )
        pcb_geometry_scan = scan_pcb_geometry(root, config, coach, policy, native_summary)
        pcb_decoupling_coverage = pcb_geometry_scan.decoupling
        pcb_protection_path_coverage = pcb_geometry_scan.protection_path
        pcb_track_width_coverage = pcb_geometry_scan.track_width
        pcb_reference_plane_coverage = pcb_geometry_scan.reference_plane
        pcb_switching_loop_coverage = pcb_geometry_scan.switching_loop
        pcb_signal_path_coverage = pcb_geometry_scan.signal_path
        pcb_keepout_coverage = pcb_geometry_scan.keepout
        pcb_rf_module_antenna_coverage = pcb_geometry_scan.rf_module_antenna
        pcb_touch_pad_clearance_coverage = pcb_geometry_scan.touch_pad_clearance
        pcb_via_under_body_candidates = pcb_geometry_scan.geometry_candidates
        pcb_component_inventory_coverage = pcb_geometry_scan.component_inventory
        pair_map: PcbDifferentialPairRuleMap | None = policy.pcb_differential_pair_rule_map
        pair_override = next(
            (
                item
                for item in policy.rules
                if item.rule_id == "pcb.differential_pair_rule_coverage"
            ),
            None,
        )
        pair_mode: Literal["review", "block", "off"] = (
            "review" if pair_override is None else pair_override.mode
        )
        if pair_map is None:
            pair_rule_coverage = PcbDifferentialPairRuleCoverageReport()
        elif pair_mode == "off":
            pair_rule_coverage = PcbDifferentialPairRuleCoverageReport(
                status="DISABLED",
                mode=pair_mode,
                map_sha256=hashlib.sha256(pair_map.model_dump_json().encode("utf-8")).hexdigest(),
            )
        else:
            try:
                pair_rule_coverage = scan_source_bound_rule_map(
                    root,
                    config,
                    pair_map,
                    coach.observed,
                    dict(coach.source_hashes),
                    native_summary,
                    pair_mode,
                )
            except (OSError, ValueError, TypeError) as exc:
                pair_rule_coverage = PcbDifferentialPairRuleCoverageReport(
                    status="BLOCKED",
                    mode=pair_mode,
                    map_sha256=hashlib.sha256(
                        pair_map.model_dump_json().encode("utf-8")
                    ).hexdigest(),
                    issue=f"Could not verify source-bound differential-pair DRC rule coverage: {exc}",
                )
        coverage = connector_coverage_from_project(root, config, coach.observed)
        stm32_pin_map_coverage = scan_stm32_pin_maps(
            root,
            policy,
            coach.observed,
            coach.netlist_sha256,
        )
        control_bias_coverage = control_input_bias_coverage_from_project(
            root,
            config,
            coach.observed,
            coach.netlist_sha256,
        )
        i2c_pullup_coverage = i2c_pullup_coverage_from_project(
            root,
            config,
            coach.observed,
            coach.netlist_sha256,
        )
        protection_coverage = external_protection_coverage_from_project(
            root,
            config,
            policy,
            coach.observed,
            coverage,
            coach.netlist_sha256,
        )
        report = evaluate_request(
            DesignLintEvaluationRequest(
                project_id=project_id,
                coach=coach,
                policy=policy,
                component_map_coverage=ComponentMapCoverageInputs(
                    connector_coverage=coverage,
                ),
                schematic_geometry=geometry_scan,
                geometry_coverage=geometry_coverage,
                external_protection_coverage=protection_coverage,
                pcb_decoupling_coverage=pcb_decoupling_coverage,
                pcb_component_inventory_coverage=pcb_component_inventory_coverage,
                pcb_track_width_coverage=pcb_track_width_coverage,
                stm32_pin_map_coverage=stm32_pin_map_coverage,
                spi_roster=spi_roster,
                usb_c_port_roster=usb_c_port_roster,
                control_input_bias_coverage=control_bias_coverage,
                i2c_pullup_heuristic_coverage=i2c_pullup_coverage,
                peer_scan_inputs=PeerDesignLintScanInputs(
                    digital_peer_voltage_context=digital_peer_voltage_context,
                    serial_peer_roster=serial_peer_roster,
                    rs485_peer_reference_context=rs485_peer_context,
                ),
                pcb_input_coverage=PcbInputCoverageInputs(
                    signal_path=pcb_signal_path_coverage,
                    keepout=pcb_keepout_coverage,
                    rf_antenna=pcb_rf_module_antenna_coverage,
                    touch_pad_clearance=pcb_touch_pad_clearance_coverage,
                ),
                pcb_mapped_coverage=PcbMappedCoverageInputs(
                    differential_pair=pair_rule_coverage,
                    switching_loop=pcb_switching_loop_coverage,
                    reference_plane=pcb_reference_plane_coverage,
                    protection_path=pcb_protection_path_coverage,
                    thermal_via=pcb_geometry_scan.thermal_via,
                ),
                pcb_dru_rule_candidates=pcb_dru_rule_candidates,
                pcb_native_drc_candidates=pcb_native_drc_candidates,
                pcb_via_under_body_candidates=pcb_via_under_body_candidates,
                schematic_property_candidates=(
                    *schematic_property_candidates,
                    *erc_settings_candidates,
                ),
            )
        )
        connectivity_snapshot = capture_connectivity_snapshot(
            project_id=project_id,
            observed=coach.observed,
            source_hashes=report.source_hashes,
            netlist_sha256=coach.netlist_sha256,
            kicad_version=config.kicad_version,
            toolchain_image=config.image,
        )
        connector_catalog = report.connector_coverage
        if (
            digest(manifest_path) != manifest_hash
            or digest(policy_path) != policy_hash
            or (
                connector_catalog is not None
                and connector_catalog.interface_catalog_path is not None
                and connector_catalog.interface_catalog_sha256 is not None
                and digest(repo_path(root, connector_catalog.interface_catalog_path))
                != connector_catalog.interface_catalog_sha256
            )
            or (
                protection_coverage.electrical_contract_path is not None
                and digest(repo_path(root, protection_coverage.electrical_contract_path))
                != protection_coverage.electrical_contract_sha256
            )
            or any(
                digest(repo_path(root, source_path)) != source_sha256
                for source_path, source_sha256 in stm32_pin_map_coverage.ioc_source_hashes.items()
            )
            or (
                spi_roster.source_path is not None
                and digest(repo_path(root, spi_roster.source_path)) != spi_roster.source_sha256
            )
            or (
                serial_peer_roster.source_path is not None
                and digest(repo_path(root, serial_peer_roster.source_path))
                != serial_peer_roster.source_sha256
            )
            or (
                rs485_peer_context.source_path is not None
                and digest(repo_path(root, rs485_peer_context.source_path))
                != rs485_peer_context.source_sha256
            )
            or (
                digital_peer_voltage_context.source_path is not None
                and digest(repo_path(root, digital_peer_voltage_context.source_path))
                != digital_peer_voltage_context.source_sha256
            )
            or (
                usb_c_port_roster.source_path is not None
                and digest(repo_path(root, usb_c_port_roster.source_path))
                != usb_c_port_roster.source_sha256
            )
            or (
                control_bias_coverage.source_path is not None
                and digest(repo_path(root, control_bias_coverage.source_path))
                != control_bias_coverage.source_sha256
            )
            or (
                i2c_pullup_coverage.source_path is not None
                and digest(repo_path(root, i2c_pullup_coverage.source_path))
                != i2c_pullup_coverage.source_sha256
            )
        ):
            raise ValueError("Project manifest or lint policy changed during inspection")
        if hashes(root, config.source_roots) != coach.source_hashes:
            raise ValueError("Declared project source changed during design-lint inspection")
        if not native_netlist_evidence_matches(native_summary, native_evidence):
            raise ValueError("Native netlist evidence changed during design-lint inspection")
        current_config = load_config(root, project.config)
        if (current_config.kicad_version, current_config.image) != (
            config.kicad_version,
            config.image,
        ):
            raise ValueError("Project toolchain changed during design-lint inspection")
        # Revalidate the assembled report so the final cross-field contract is
        # checked after adding manifest, policy, and connectivity evidence.
        return DesignLintReport.model_validate(
            {
                **report.model_dump(mode="python"),
                "project_manifest_sha256": manifest_hash,
                "policy_path": policy_path.relative_to(root).as_posix(),
                "policy_sha256": policy_hash,
                "connectivity_snapshot": connectivity_snapshot,
            }
        )
    except (OSError, ValueError, StopIteration) as exc:
        return DesignLintReport(
            status="BLOCKED",
            project_id=project_id,
            native_summary=coach.native_summary,
            native_status=coach.native_status,
            issues=(str(exc),),
            next_actions=("Repair the project-owned policy or source inventory, then rerun lint.",),
        )

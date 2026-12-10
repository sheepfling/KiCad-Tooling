"""Source-bound project inspection orchestration for design lint."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from .connector_coverage_source import connector_coverage_from_project
from .contract_coach import inspect_summary as inspect_contract_summary
from .contract_coach_models import ContractCoachReport
from .contracts import read_model, repo_path
from .design_lint_catalog import rule_catalog
from .design_lint_component_coverage import ComponentMapCoverageInputs
from .design_lint_connectivity_snapshot_models import DesignLintConnectivitySnapshotContext
from .design_lint_connector_coverage import external_protection_coverage_from_project
from .design_lint_evaluation_types import DesignLintEvaluationRequest
from .design_lint_evaluator import evaluate_request
from .design_lint_inspection_models import DesignLintInspectionRequest
from .design_lint_pcb_coverage_policy import PcbMappedCoverageInputs
from .design_lint_pcb_drc_candidate_binding import PcbDrcCandidateSourceIdentity
from .design_lint_pcb_geometry_coverage_policy import PcbInputCoverageInputs
from .design_lint_pcb_geometry_scan import scan_pcb_geometry
from .design_lint_peer_evaluation import PeerDesignLintScanInputs
from .design_lint_policy_indexes import DesignLintPolicyIndexes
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
from .design_lint_project_inspection_abort_report import (
    ProjectInspectionAbortReportInput,
    blocked_report_for_inspection_failure,
)
from .design_lint_project_sources import capture_design_lint_project_sources
from .design_lint_report_evidence_validation import ProjectPolicySourceIdentity
from .design_lint_report_models import DesignLintReport
from .design_lint_report_status_models import (
    ProjectInspectionStage,
)
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .design_lint_schematic_coverage import scan_schematic_geometry
from .design_lint_stm32_coverage import scan_stm32_pin_maps
from .discovery import load_config
from .electrical_contract_source_binding import ElectricalContractSourceIdentity
from .evidence import digest
from .interface_catalog_models import InterfaceCatalogSourceIdentity
from .native_netlist_evidence import (
    capture_native_netlist_evidence,
    native_netlist_evidence_matches,
)
from .native_project_validation_models import ValidationSummary
from .native_summary_binding import validate_native_toolchain
from .pcb_drc_exclusion_report_source_models import PcbDrcExclusionReportSourceScan
from .pcb_drc_exclusion_report_source_service import (
    capture_pcb_drc_exclusion_report_source_review,
)
from .pcb_drc_global_severity_candidates import (
    pcb_drc_global_severity_candidates_from_report_source,
)
from .pcb_drc_global_severity_capture import capture_pcb_drc_global_severity_source_scan
from .pcb_drc_global_severity_report_source_models import (
    PcbDrcGlobalSeverityReportSourceScan,
)
from .pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbDifferentialPairRuleMap,
)
from .pcb_drc_source_scan import scan_source_bound_rule_map
from .pcb_dru_rule_report_source_models import PcbDruRuleReportSourceScan
from .pcb_dru_rule_report_source_service import capture_pcb_dru_rule_report_source_review
from .pcb_mechanical_edge_clearance import mechanical_edge_rule_coverage_candidates
from .project_configuration_sources import ProjectConfigurationSources
from .project_source_hashes import hash_project_sources as hashes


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
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> DesignLintReport:
    """Run source-bound lint from one typed request through the canonical evaluator."""
    project_id = request.project_id
    native_summary = request.native_summary
    root = root.resolve()
    project_policy_identity: ProjectPolicySourceIdentity | None = None
    inspection_stage: ProjectInspectionStage = "native_evidence_capture"
    coach: ContractCoachReport | None = None
    policy: DesignLintPolicy | None = None
    pcb_drc_global_severity_source_scan: PcbDrcGlobalSeverityReportSourceScan | None = None
    pcb_dru_rule_report_source_scan: PcbDruRuleReportSourceScan | None = None
    pcb_drc_exclusion_report_source_scan: PcbDrcExclusionReportSourceScan | None = None
    try:
        try:
            native_evidence = capture_native_netlist_evidence(native_summary)
        except OSError:
            native_evidence = None
        inspection_stage = "project_policy_capture"
        project_sources = capture_design_lint_project_sources(
            root,
            project_id,
            configuration_sources=project_configuration_sources,
        )
        inspection_stage = "contract_coach_capture"
        coach = inspect_contract_summary(
            root,
            project_id,
            native_summary,
            project_configuration_sources=project_sources.configuration,
        )
        project = project_sources.project
        project_policy_identity = project_sources.policy_identity
        manifest_hash = project_policy_identity.project_manifest_sha256
        config = project_sources.config
        policy = config.design_lint or DesignLintPolicy()
        policy_indexes = DesignLintPolicyIndexes(policy)
        design_lint_rule_modes = DesignLintRuleModeIndex(rule_catalog(), policy_indexes)
        if coach.status != "READY_FOR_REVIEW" or coach.observed is None:
            inspection_stage = "report_evaluation"
            report = evaluate_request(
                DesignLintEvaluationRequest(
                    project_id=project_id,
                    coach=coach,
                    policy=policy,
                    component_map_coverage=ComponentMapCoverageInputs(),
                    rule_modes=design_lint_rule_modes,
                    project_policy_identity=project_policy_identity,
                    native_netlist_evidence_identity=native_evidence,
                )
            )
            project_sources.require_current(root)
            return report
        inspection_stage = "native_evidence_validation"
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
        validate_native_toolchain(
            read_model(summary_path, ValidationSummary),
            config,
            project_sources.toolchains_document.source,
        )
        if hashes(root, config.source_roots) != coach.source_hashes:
            raise ValueError("Declared source changed while reading design-lint policy")
        inspection_stage = "coverage_analysis"
        mechanical_edge_rule_candidates = mechanical_edge_rule_coverage_candidates(
            root,
            project_sources.configuration,
            policy,
            coach.source_hashes,
            native_summary,
            policy_indexes=policy_indexes,
        )
        pcb_dru_rule_source_review = capture_pcb_dru_rule_report_source_review(
            root,
            config,
            coach.source_hashes,
        )
        pcb_dru_rule_report_source_scan = pcb_dru_rule_source_review.source_scan
        if pcb_dru_rule_source_review.issue is not None:
            raise ValueError(pcb_dru_rule_source_review.issue)
        pcb_dru_rule_candidates = (
            *mechanical_edge_rule_candidates,
            *pcb_dru_rule_source_review.candidates,
        )
        pcb_drc_global_severity_source_scan = capture_pcb_drc_global_severity_source_scan(
            root,
            config,
            coach.source_hashes,
        )
        pcb_drc_exclusion_source_review = capture_pcb_drc_exclusion_report_source_review(
            root,
            config,
            coach.source_hashes,
        )
        pcb_drc_exclusion_report_source_scan = pcb_drc_exclusion_source_review.source_scan
        if pcb_drc_exclusion_source_review.issue is not None:
            raise ValueError(pcb_drc_exclusion_source_review.issue)
        pcb_native_drc_candidates = (
            *pcb_drc_global_severity_candidates_from_report_source(
                pcb_drc_global_severity_source_scan
            ),
            *pcb_drc_exclusion_source_review.candidates,
        )
        spi_roster = spi_roster_context(root, config)
        serial_peer_roster = serial_peer_roster_context(root, config)
        rs485_peer_context = rs485_peer_reference_context(root, config)
        digital_peer_voltage_context = build_digital_peer_voltage_context(root, config)
        usb_c_port_roster = usb_c_port_roster_context(root, config)
        geometry_result = scan_schematic_geometry(
            root,
            config,
            coach,
            rule_modes=design_lint_rule_modes,
        )
        geometry_scan = geometry_result.scan
        geometry_coverage = geometry_result.coverage
        pcb_geometry_coverage = scan_pcb_geometry(
            root,
            config,
            coach,
            policy,
            native_summary,
            policy_indexes=policy_indexes,
            project_configuration_sources=project_sources.configuration,
        )
        pcb_decoupling_coverage = pcb_geometry_coverage.decoupling
        pcb_protection_path_coverage = pcb_geometry_coverage.protection_path
        pcb_track_width_coverage = pcb_geometry_coverage.track_width
        pcb_reference_plane_coverage = pcb_geometry_coverage.reference_plane
        pcb_switching_loop_coverage = pcb_geometry_coverage.switching_loop
        pcb_signal_path_coverage = pcb_geometry_coverage.signal_path
        pcb_keepout_coverage = pcb_geometry_coverage.keepout
        pcb_rf_module_antenna_coverage = pcb_geometry_coverage.rf_antenna
        pcb_touch_pad_clearance_coverage = pcb_geometry_coverage.touch_pad_clearance
        pcb_component_inventory_coverage = pcb_geometry_coverage.component_inventory
        pcb_thermal_via_coverage = pcb_geometry_coverage.thermal_via
        pair_map: PcbDifferentialPairRuleMap | None = policy.pcb_differential_pair_rule_map
        pair_override = policy_indexes.rule_overrides.get("pcb.differential_pair_rule_coverage")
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
                    project_sources.configuration,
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
        coverage = connector_coverage_from_project(
            root,
            config,
            coach.observed,
            coach.netlist_sha256,
            manifest_hash,
        )
        interface_catalog_source_identity = (
            None
            if coverage.interface_catalog_path is None or coverage.interface_catalog_sha256 is None
            else InterfaceCatalogSourceIdentity(
                path=coverage.interface_catalog_path,
                sha256=coverage.interface_catalog_sha256,
            )
        )
        stm32_pin_map_coverage = scan_stm32_pin_maps(
            root,
            policy,
            coach.observed,
            coach.netlist_sha256,
            policy_indexes=policy_indexes,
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
        electrical_contract_source_identity = (
            None
            if config.electrical is None
            else ElectricalContractSourceIdentity(
                path=repo_path(root, config.electrical).relative_to(root).as_posix(),
                sha256=digest(repo_path(root, config.electrical)),
            )
        )
        protection_coverage = external_protection_coverage_from_project(
            root,
            config,
            policy,
            coach.observed,
            coverage,
            coach.netlist_sha256,
        )
        inspection_stage = "report_evaluation"
        report = evaluate_request(
            DesignLintEvaluationRequest(
                project_id=project_id,
                coach=coach,
                policy=policy,
                project_policy_identity=project_policy_identity,
                connectivity_snapshot_context=DesignLintConnectivitySnapshotContext(
                    kicad_version=config.kicad_version,
                    toolchain_image=config.image,
                ),
                component_map_coverage=ComponentMapCoverageInputs(
                    connector_coverage=coverage,
                ),
                rule_modes=design_lint_rule_modes,
                native_netlist_evidence_identity=native_evidence,
                schematic_geometry=geometry_scan,
                geometry_coverage=geometry_coverage,
                external_protection_coverage=protection_coverage,
                pcb_decoupling_coverage=pcb_decoupling_coverage,
                pcb_component_inventory_coverage=pcb_component_inventory_coverage,
                pcb_track_width_coverage=pcb_track_width_coverage,
                stm32_pin_map_coverage=stm32_pin_map_coverage,
                current_stm32_ioc_source_hashes=stm32_pin_map_coverage.ioc_source_hashes,
                current_interface_catalog_source_identity=interface_catalog_source_identity,
                spi_roster=spi_roster,
                usb_c_port_roster=usb_c_port_roster,
                control_input_bias_coverage=control_bias_coverage,
                i2c_pullup_heuristic_coverage=i2c_pullup_coverage,
                electrical_contract_source_identity=electrical_contract_source_identity,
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
                    thermal_via=pcb_thermal_via_coverage,
                ),
                pcb_mapped_coverage=PcbMappedCoverageInputs(
                    differential_pair=pair_rule_coverage,
                    switching_loop=pcb_switching_loop_coverage,
                    reference_plane=pcb_reference_plane_coverage,
                    protection_path=pcb_protection_path_coverage,
                ),
                pcb_dru_rule_candidates=pcb_dru_rule_candidates,
                pcb_native_drc_candidates=pcb_native_drc_candidates,
                current_pcb_drc_source_identity=PcbDrcCandidateSourceIdentity(
                    project_id=project_id,
                    project_kind=config.kind,
                    kicad_version=config.kicad_version,
                    source_hashes=coach.source_hashes,
                ),
                pcb_drc_global_severity_source_scan=pcb_drc_global_severity_source_scan,
                pcb_dru_rule_report_source_scan=pcb_dru_rule_report_source_scan,
                pcb_drc_exclusion_report_source_scan=pcb_drc_exclusion_report_source_scan,
            )
        )
        inspection_stage = "source_freshness_validation"
        connector_catalog = report.connector_coverage
        if (
            (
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
            or any(
                source is not None and digest(repo_path(root, source.path)) != source.sha256
                for source in (
                    spi_roster.source_identity,
                    serial_peer_roster.source_identity,
                    rs485_peer_context.source_identity,
                    digital_peer_voltage_context.source_identity,
                    usb_c_port_roster.source,
                )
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
            or (
                pcb_drc_global_severity_source_scan.source_sha256 is not None
                and digest(repo_path(root, pcb_drc_global_severity_source_scan.project_path))
                != pcb_drc_global_severity_source_scan.source_sha256
            )
            or (
                pcb_drc_exclusion_report_source_scan.source_sha256 is not None
                and digest(repo_path(root, pcb_drc_exclusion_report_source_scan.project_path))
                != pcb_drc_exclusion_report_source_scan.source_sha256
            )
            or (
                pcb_dru_rule_report_source_scan.rule_source_observed_sha256 is not None
                and digest(repo_path(root, pcb_dru_rule_report_source_scan.rule_source_path))
                != pcb_dru_rule_report_source_scan.rule_source_observed_sha256
            )
            or (
                pcb_dru_rule_report_source_scan.failure_source_observed_sha256 is not None
                and pcb_dru_rule_report_source_scan.failure_source_path is not None
                and digest(repo_path(root, pcb_dru_rule_report_source_scan.failure_source_path))
                != pcb_dru_rule_report_source_scan.failure_source_observed_sha256
            )
            or (
                any(
                    digest(repo_path(root, source.source_path)) != source.source_sha256
                    for source in (
                        pcb_dru_rule_report_source_scan.project_source,
                        pcb_dru_rule_report_source_scan.board_source,
                    )
                    if source is not None
                )
            )
        ):
            raise ValueError("Project manifest or lint policy changed during inspection")
        project_sources.require_current(root)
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
        project_sources.require_current(root)
        return report
    except (OSError, ValueError, StopIteration) as exc:
        return blocked_report_for_inspection_failure(
            ProjectInspectionAbortReportInput(
                project_id=project_id,
                native_summary=native_summary,
                stage=inspection_stage,
                coach=coach,
                policy=policy,
                project_policy_identity=project_policy_identity,
                pcb_drc_global_severity_source_scan=pcb_drc_global_severity_source_scan,
                pcb_dru_rule_report_source_scan=pcb_dru_rule_report_source_scan,
                pcb_drc_exclusion_report_source_scan=pcb_drc_exclusion_report_source_scan,
            ),
            exc,
        )

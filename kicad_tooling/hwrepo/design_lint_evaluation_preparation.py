"""Normalize project evidence and policy before theme-specific lint scans."""

from __future__ import annotations

from dataclasses import replace

from .bus_signal_pairs import resolve_complementary_pin_function_aliases
from .component_roles import resolve_component_role_map
from .control_input_bias import (
    ControlInputBiasCoverageRequest,
    resolve_control_input_bias_coverage,
)
from .control_input_models import ControlInputBiasHeuristicCoverage
from .design_lint_candidate_input_preparation import prepare_candidate_inputs
from .design_lint_catalog import rule_catalog
from .design_lint_component_coverage import (
    ComponentMapCoverageRequest,
    resolve_component_map_coverage,
    resolve_connector_coverage_binding,
)
from .design_lint_connectivity_snapshot import capture_connectivity_snapshot_if_available
from .design_lint_evaluation_coverage_binding import (
    DesignLintCoverageBindingFailure,
    coverage_binding_failure_result,
)
from .design_lint_evaluation_types import (
    DesignLintEvaluationPreparation,
    DesignLintEvaluationPreparationResult,
    DesignLintEvaluationRequest,
)
from .design_lint_missing_evidence import (
    DesignLintMissingEvidenceInput,
    missing_evidence_report,
)
from .design_lint_pcb_drc_candidate_binding import assess_pcb_drc_candidate_sources
from .design_lint_pcb_evaluation_preparation import (
    DesignLintPcbEvaluationPreparationRequest,
    prepare_pcb_evaluation,
)
from .design_lint_peer_evaluation import scan_peer_design_lint_evidence
from .design_lint_policy_indexes import policy_indexes_for
from .design_lint_report_models import DesignLintReport
from .design_lint_report_status_evidence import DesignLintResolvedCoverage
from .design_lint_report_status_models import (
    CoachProjectIdentityMismatchEvidence,
    ReportStatusIssueGroup,
    project_report_status_issues,
)
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .design_lint_schematic_coverage import (
    resolve_schematic_geometry_coverage,
)
from .design_lint_stm32_coverage import resolve_stm32_pin_map_coverage
from .electrical_contract_peer_context_binding import (
    ElectricalContractPeerContextBindingRequest,
    bind_electrical_contract_peer_contexts,
)
from .external_protection import (
    ExternalProtectionCoverageRequest,
    resolve_external_protection_coverage,
)
from .external_protection_models import external_protection_map_sha256
from .i2c_pullup_heuristics import I2cPullupCoverageRequest, resolve_i2c_pullup_coverage
from .i2c_pullup_models import I2cPullupHeuristicCoverage


def prepare_evaluation(
    request: DesignLintEvaluationRequest,
) -> DesignLintEvaluationPreparationResult:
    """Resolve coverage states, reject stale inputs, and validate required evidence."""
    coach = request.coach
    policy = request.policy
    project_policy_identity = request.project_policy_identity
    project_manifest_sha256 = (
        None if project_policy_identity is None else project_policy_identity.project_manifest_sha256
    )
    project_policy_path = (
        None if project_policy_identity is None else project_policy_identity.policy_path
    )
    project_policy_sha256 = (
        None if project_policy_identity is None else project_policy_identity.policy_sha256
    )
    catalog = request.rule_modes.catalog if request.rule_modes is not None else rule_catalog()
    coach_has_source_identity = bool(coach.source_hashes) or coach.native_summary is not None
    if coach_has_source_identity and coach.project_id != request.project_id:
        issue = (
            f"Contract coach evidence belongs to project {coach.project_id!r}, "
            f"not requested project {request.project_id!r}"
        )
        status_issues = project_report_status_issues(
            (
                ReportStatusIssueGroup(
                    messages=(issue,),
                    cause_code="coach_project_identity_mismatch",
                    coach_project_identity_mismatch=CoachProjectIdentityMismatchEvidence(
                        requested_project_id=request.project_id,
                        observed_project_id=coach.project_id,
                        observed_project_kind=coach.project_kind,
                        observed_source_hashes=coach.source_hashes,
                        observed_netlist_sha256=coach.netlist_sha256,
                        observed_native_summary=coach.native_summary,
                        observed_native_status=coach.native_status,
                        observed_native_netlist_evidence_identity=(
                            request.native_netlist_evidence_identity
                            if coach.native_summary is not None
                            else None
                        ),
                    ),
                ),
            )
        )
        return DesignLintEvaluationPreparationResult(
            report=DesignLintReport(
                schema_version=request.report_schema_version,
                status="BLOCKED",
                project_id=request.project_id,
                # Keep foreign project identities out of the selected project's report. The
                # mismatch evidence above retains the observed hashes for diagnosis.
                source_hashes={},
                project_manifest_sha256=project_manifest_sha256,
                policy_path=project_policy_path,
                policy_sha256=project_policy_sha256,
                rule_catalog=catalog,
                rule_overrides=request.policy.rules,
                pcb_drc_global_severity_source_scan=(request.pcb_drc_global_severity_source_scan),
                pcb_dru_rule_report_source_scan=request.pcb_dru_rule_report_source_scan,
                pcb_drc_exclusion_report_source_scan=(request.pcb_drc_exclusion_report_source_scan),
                status_basis=status_issues.basis,
                issues=status_issues.issues,
                next_actions=(
                    "Capture contract-coach evidence for the requested project and rerun design lint.",
                ),
            )
        )
    native_netlist_report_evidence = request.native_netlist_report_evidence
    report_schema_version = request.report_schema_version
    pcb_drc_binding = assess_pcb_drc_candidate_sources(
        candidates=request.pcb_dru_rule_candidates + request.pcb_native_drc_candidates,
        project_id=request.project_id,
        coach_project_id=coach.project_id,
        coach_project_kind=coach.project_kind,
        coach_source_hashes=coach.source_hashes,
        current_source=request.current_pcb_drc_source_identity,
    )
    if pcb_drc_binding.messages:
        if pcb_drc_binding.evidence is None:
            raise AssertionError(
                "Blocked PCB DRC source binding requires typed comparison evidence"
            )
        status_issues = project_report_status_issues(
            (
                ReportStatusIssueGroup(
                    messages=pcb_drc_binding.messages,
                    cause_code="pcb_drc_candidate_source_binding",
                    pcb_drc_candidate_source_binding=pcb_drc_binding.evidence,
                ),
            )
        )
        return DesignLintEvaluationPreparationResult(
            report=DesignLintReport(
                schema_version=report_schema_version,
                status="BLOCKED",
                project_id=request.project_id,
                source_hashes=coach.source_hashes,
                netlist_sha256=coach.netlist_sha256,
                native_summary=coach.native_summary,
                native_status=coach.native_status,
                native_netlist_evidence=native_netlist_report_evidence,
                project_manifest_sha256=project_manifest_sha256,
                policy_path=project_policy_path,
                policy_sha256=project_policy_sha256,
                rule_catalog=catalog,
                rule_overrides=request.policy.rules,
                pcb_drc_global_severity_source_scan=(request.pcb_drc_global_severity_source_scan),
                pcb_dru_rule_report_source_scan=request.pcb_dru_rule_report_source_scan,
                pcb_drc_exclusion_report_source_scan=(request.pcb_drc_exclusion_report_source_scan),
                status_basis=status_issues.basis,
                issues=status_issues.issues,
                next_actions=(
                    (
                        "Recapture the current PCB project source inventory and rebuild the "
                        "direct DRC candidates before evaluating them."
                    ),
                ),
            )
        )
    peer_context_binding = bind_electrical_contract_peer_contexts(
        ElectricalContractPeerContextBindingRequest(
            current_source=request.electrical_contract_source_identity,
            spi_roster=request.spi_roster,
            usb_c_port_roster=request.usb_c_port_roster,
            peer_scan_inputs=request.peer_scan_inputs,
        )
    )
    request = replace(
        request,
        spi_roster=peer_context_binding.spi_roster,
        usb_c_port_roster=peer_context_binding.usb_c_port_roster,
        peer_scan_inputs=peer_context_binding.peer_scan_inputs,
    )
    bound_connector_coverage = resolve_connector_coverage_binding(
        request.component_map_coverage.connector_coverage,
        coach.netlist_sha256,
        request.current_interface_catalog_source_identity,
    )
    if bound_connector_coverage is not request.component_map_coverage.connector_coverage:
        request = replace(
            request,
            component_map_coverage=replace(
                request.component_map_coverage,
                connector_coverage=bound_connector_coverage,
            ),
        )
    rule_modes = request.rule_modes
    if rule_modes is None:
        policy_indexes = policy_indexes_for(policy, None)
        rule_modes = DesignLintRuleModeIndex(catalog, policy_indexes)
    else:
        policy_indexes = rule_modes.policy_indexes
    pcb_preparation = prepare_pcb_evaluation(
        DesignLintPcbEvaluationPreparationRequest(
            policy=policy,
            policy_indexes=policy_indexes,
            project_kind=coach.project_kind,
            source_hashes=coach.source_hashes,
            netlist_sha256=coach.netlist_sha256,
            input_coverage=replace(
                request.pcb_input_coverage,
                decoupling=request.pcb_decoupling_coverage,
            ),
            mapped_coverage=replace(
                request.pcb_mapped_coverage,
                track_width=(
                    request.pcb_track_width_coverage
                    if request.pcb_track_width_coverage is not None
                    else request.pcb_mapped_coverage.track_width
                ),
            ),
            component_inventory_coverage=request.pcb_component_inventory_coverage,
            dru_rule_candidates=request.pcb_dru_rule_candidates,
            native_drc_candidates=request.pcb_native_drc_candidates,
        )
    )
    input_pcb_coverage = pcb_preparation.input_coverage
    mapped_pcb_coverage = pcb_preparation.mapped_coverage
    protection_resolution = resolve_external_protection_coverage(
        ExternalProtectionCoverageRequest(
            coverage=request.external_protection_coverage,
            current_netlist_sha256=coach.netlist_sha256,
            current_map_sha256=(
                None
                if policy.external_protection_map is None
                else external_protection_map_sha256(policy.external_protection_map)
            ),
            current_electrical_contract_source=request.electrical_contract_source_identity,
        )
    )
    external_protection_coverage = protection_resolution.coverage
    protection_issue = protection_resolution.binding_issue
    control_resolution = resolve_control_input_bias_coverage(
        ControlInputBiasCoverageRequest(
            coverage=request.control_input_bias_coverage,
            current_netlist_sha256=coach.netlist_sha256,
            current_electrical_contract_source=request.electrical_contract_source_identity,
        )
    )
    control_coverage = control_resolution.coverage
    if control_coverage is None:
        control_coverage = ControlInputBiasHeuristicCoverage(status="NOT_CONFIGURED")
    control_issue = control_resolution.binding_issue
    if control_issue is not None:
        return coverage_binding_failure_result(
            request,
            DesignLintCoverageBindingFailure(
                cause="control_input_coverage_binding",
                message=control_issue,
                next_action=(
                    "Recreate control-input bias coverage from the current native netlist and contract."
                ),
                control_input_bias_coverage=control_coverage,
            ),
            catalog=catalog,
            protection_issue=protection_issue,
            external_protection_coverage=external_protection_coverage,
            pcb_preparation=pcb_preparation,
        )
    i2c_resolution = resolve_i2c_pullup_coverage(
        I2cPullupCoverageRequest(
            coverage=request.i2c_pullup_heuristic_coverage,
            current_netlist_sha256=coach.netlist_sha256,
            current_electrical_contract_source=request.electrical_contract_source_identity,
        )
    )
    i2c_coverage = i2c_resolution.coverage
    if i2c_coverage is None:
        i2c_coverage = I2cPullupHeuristicCoverage(status="NOT_CONFIGURED")
    i2c_issue = i2c_resolution.binding_issue
    if i2c_issue is not None:
        return coverage_binding_failure_result(
            request,
            DesignLintCoverageBindingFailure(
                cause="i2c_pullup_coverage_binding",
                message=i2c_issue,
                next_action=(
                    "Recreate I2C pull-up coverage from the current native netlist and contract."
                ),
                i2c_pullup_coverage=i2c_coverage,
            ),
            catalog=catalog,
            protection_issue=protection_issue,
            external_protection_coverage=external_protection_coverage,
            pcb_preparation=pcb_preparation,
        )

    stm32_pin_map_resolution = resolve_stm32_pin_map_coverage(
        coach,
        policy,
        request.stm32_pin_map_coverage,
        current_ioc_source_hashes=request.current_stm32_ioc_source_hashes,
        policy_indexes=policy_indexes,
    )
    stm32_pin_map_coverage = stm32_pin_map_resolution.coverage
    source_hashes = stm32_pin_map_resolution.source_hashes
    if coach.status != "READY_FOR_REVIEW" or coach.observed is None:
        connectivity_snapshot = capture_connectivity_snapshot_if_available(
            project_id=request.project_id,
            observed=coach.observed,
            source_hashes=coach.source_hashes,
            netlist_sha256=coach.netlist_sha256,
            context=request.connectivity_snapshot_context,
        )
        component_map_coverage = resolve_component_map_coverage(
            ComponentMapCoverageRequest(
                policy=policy,
                observed=None,
                netlist_sha256=None,
                inputs=request.component_map_coverage,
            )
        )
        return DesignLintEvaluationPreparationResult(
            report=missing_evidence_report(
                DesignLintMissingEvidenceInput(
                    project_id=request.project_id,
                    coach=coach,
                    rule_modes=rule_modes,
                    component_map_coverage=component_map_coverage,
                    stm32_pin_map_coverage=stm32_pin_map_coverage,
                    pcb_input_coverage=input_pcb_coverage,
                    pcb_mapped_coverage=mapped_pcb_coverage,
                    external_protection_coverage=external_protection_coverage,
                    project_policy_identity=project_policy_identity,
                    connectivity_snapshot=connectivity_snapshot,
                )
            )
        )

    component_role_resolution = resolve_component_role_map(
        coach.observed,
        policy.component_role_map,
        netlist_sha256=coach.netlist_sha256,
    )
    complementary_alias_resolution = resolve_complementary_pin_function_aliases(
        coach.observed,
        policy.complementary_pin_function_alias_map,
        netlist_sha256=coach.netlist_sha256,
    )
    geometry_coverage = resolve_schematic_geometry_coverage(
        scan=request.schematic_geometry,
        supplied=request.geometry_coverage,
        netlist_sha256=coach.netlist_sha256,
        source_hashes=coach.source_hashes,
        rule_modes=rule_modes,
    )

    component_map_coverage = resolve_component_map_coverage(
        ComponentMapCoverageRequest(
            policy=policy,
            observed=coach.observed,
            netlist_sha256=coach.netlist_sha256,
            inputs=request.component_map_coverage,
        )
    )
    pcb_candidate_inputs = pcb_preparation.candidate_inputs
    coverage = DesignLintResolvedCoverage(
        geometry=geometry_coverage,
        i2c_address=component_map_coverage.i2c_address,
        external_protection=external_protection_coverage,
        crystal_network=component_map_coverage.crystal_network,
        regulator_feedback=component_map_coverage.regulator_feedback,
        signal_divider=component_map_coverage.signal_divider,
        rc_filter=component_map_coverage.rc_filter,
        connector_return_distribution=component_map_coverage.connector_return_distribution,
        connector_coverage=request.component_map_coverage.connector_coverage,
        pcb_decoupling=input_pcb_coverage.decoupling,
        pcb_component_inventory=pcb_preparation.component_inventory_coverage,
        pcb_protection_path=mapped_pcb_coverage.protection_path,
        pcb_track_width=mapped_pcb_coverage.track_width,
        pcb_reference_plane=mapped_pcb_coverage.reference_plane,
        pcb_switching_loop=pcb_preparation.switching_loop_coverage,
        pcb_differential_pair=pcb_preparation.differential_pair_coverage,
        pcb_signal_path=input_pcb_coverage.signal_path,
        pcb_keepout=input_pcb_coverage.keepout,
        pcb_rf_module_antenna=input_pcb_coverage.rf_antenna,
        pcb_touch_pad_clearance=input_pcb_coverage.touch_pad_clearance,
        pcb_thermal_via=input_pcb_coverage.thermal_via,
        stm32_pin_map=stm32_pin_map_coverage,
        control_input_bias=control_coverage,
        i2c_pullup_heuristic=i2c_coverage,
    )
    peer_evidence = scan_peer_design_lint_evidence(
        observed=coach.observed,
        netlist_sha256=coach.netlist_sha256,
        connector_coverage=request.component_map_coverage.connector_coverage,
        inputs=request.peer_scan_inputs,
        usb_data_path_map=policy.usb_data_path_map,
        rule_modes=rule_modes,
    )
    candidate_inputs = prepare_candidate_inputs(
        request=request,
        observed=coach.observed,
        coverage=coverage,
        pcb_inputs=pcb_candidate_inputs,
        peer_evidence=peer_evidence,
        complementary_alias_resolution=complementary_alias_resolution,
        rule_modes=rule_modes,
    )
    prepared = DesignLintEvaluationPreparation(
        request=request,
        peer_context_binding=peer_context_binding,
        source_hashes=source_hashes,
        input_pcb_coverage=input_pcb_coverage,
        mapped_pcb_coverage=mapped_pcb_coverage,
        coverage=coverage,
        candidate_inputs=candidate_inputs,
        peer_evidence=peer_evidence,
        component_role_resolution=component_role_resolution,
        complementary_alias_resolution=complementary_alias_resolution,
        rule_modes=rule_modes,
    )
    return DesignLintEvaluationPreparationResult(prepared=prepared)

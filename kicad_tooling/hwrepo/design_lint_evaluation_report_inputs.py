"""Build finalized report inputs and early error reports from staged lint state."""

from __future__ import annotations

from .control_candidate_report_source_projection import (
    capture_control_candidate_report_source_scan,
)
from .design_lint_connectivity_snapshot import capture_connectivity_snapshot_if_available
from .design_lint_connector_scope_singleton_report_sources import (
    capture_connector_scope_singleton_report_source_scan,
)
from .design_lint_evaluation_candidates import require_prepared_peer_coverage
from .design_lint_evaluation_types import (
    DesignLintEvaluationCandidates,
    DesignLintEvaluationPreparation,
    DesignLintEvaluationReportInput,
    DesignLintFindingDisposition,
)
from .design_lint_i2c_pullup_report_source_projection import (
    capture_i2c_pullup_candidate_report_source_scan,
)
from .design_lint_led_current_report_sources import capture_led_current_range_report_source_scan
from .design_lint_oscillator_output_path_report_sources import (
    capture_oscillator_output_path_report_source_scan,
)
from .design_lint_pcb_thermal_pad_scope_report_sources import (
    capture_thermal_pad_scope_report_source_scan,
)
from .design_lint_power_path_report_sources import (
    capture_power_path_candidate_report_source_scan,
)
from .design_lint_power_sequence_report_sources import (
    capture_power_sequence_candidate_report_source_scan,
)
from .design_lint_protocol_report_sources import capture_protocol_candidate_report_source_scan
from .design_lint_report_evidence_validation import ReportSourceIdentityEvidence
from .design_lint_report_models import DesignLintReport
from .design_lint_report_status_models import (
    ReportStatusIssueGroup,
    project_report_status_issues,
)
from .design_lint_report_status_validation import PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION
from .schematic_geometry_report_source_projection import (
    capture_schematic_geometry_report_source,
)


def evaluation_report_input(
    prepared: DesignLintEvaluationPreparation,
    candidates: DesignLintEvaluationCandidates,
    disposition: DesignLintFindingDisposition,
) -> DesignLintEvaluationReportInput:
    """Combine completed stages into the stable report-assembly input."""
    if disposition.issue is not None:
        raise ValueError("Blocked finding disposition cannot enter report assembly")
    require_prepared_peer_coverage(prepared, candidates)
    request = prepared.request
    coverage = prepared.coverage
    source_identity = report_source_identity(prepared)
    netlist_candidate_source_scan = capture_protocol_candidate_report_source_scan(
        candidates.items,
        request.coach.observed,
        coverage.connector_coverage,
        request.coach.netlist_sha256,
    )
    thermal_pad_scope_source_scan = None
    if request.report_schema_version == PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION:
        thermal_pad_scope_source_scan = capture_thermal_pad_scope_report_source_scan(
            candidates.items,
            netlist_candidate_source_scan,
            project_kind=request.coach.project_kind,
            project_manifest_sha256=source_identity.project_manifest_sha256,
            thermal_via_map=request.policy.pcb_thermal_via_map,
        )
    return DesignLintEvaluationReportInput(
        source_identity=source_identity,
        native_summary=request.coach.native_summary,
        native_status=request.coach.native_status,
        rule_modes=prepared.rule_modes,
        disposition=disposition,
        coverage=coverage,
        component_role_resolution=prepared.component_role_resolution,
        complementary_alias_resolution=prepared.complementary_alias_resolution,
        candidate_results=candidates,
        peer_context_binding=prepared.peer_context_binding,
        schematic_geometry_source=capture_schematic_geometry_report_source(
            request.schematic_geometry,
            request.coach.netlist_sha256,
        ),
        control_candidate_source_scan=capture_control_candidate_report_source_scan(
            candidates.items,
            coverage.control_input_bias,
            request.coach.netlist_sha256,
        ),
        i2c_pullup_candidate_scan=capture_i2c_pullup_candidate_report_source_scan(
            candidates.items,
            coverage.i2c_pullup_heuristic,
            request.coach.netlist_sha256,
        ),
        power_path_candidate_source_scan=capture_power_path_candidate_report_source_scan(
            candidates.items,
            candidates.mapped_check_runs,
            request.coach.netlist_sha256,
        ),
        power_sequence_candidate_source_scan=capture_power_sequence_candidate_report_source_scan(
            candidates.items,
            candidates.mapped_check_runs,
            request.coach.netlist_sha256,
            request.policy.power_sequence_map,
        ),
        oscillator_output_path_candidate_source_scan=(
            capture_oscillator_output_path_report_source_scan(
                candidates.items,
                candidates.mapped_check_runs,
                request.coach.netlist_sha256,
                request.policy.oscillator_output_path_map,
            )
        ),
        led_current_range_candidate_source_scan=capture_led_current_range_report_source_scan(
            candidates.items,
            candidates.mapped_check_runs,
            request.coach.netlist_sha256,
            request.policy.led_current_map,
            request.coach.observed,
        ),
        connector_scope_singleton_source_scan=capture_connector_scope_singleton_report_source_scan(
            candidates.items,
            request.coach.observed,
            coverage.connector_coverage,
            request.coach.netlist_sha256,
        ),
        netlist_candidate_source_scan=netlist_candidate_source_scan,
        pcb_thermal_pad_scope_source_scan=thermal_pad_scope_source_scan,
        schema_version=request.report_schema_version,
        pcb_drc_global_severity_source_scan=request.pcb_drc_global_severity_source_scan,
        pcb_dru_rule_report_source_scan=request.pcb_dru_rule_report_source_scan,
        pcb_drc_exclusion_report_source_scan=request.pcb_drc_exclusion_report_source_scan,
    )


def report_source_identity(
    prepared: DesignLintEvaluationPreparation,
) -> ReportSourceIdentityEvidence:
    """Bind report identity to the selected project and prepared source inventory."""
    return ReportSourceIdentityEvidence(
        project_id=prepared.request.project_id,
        source_hashes=prepared.source_hashes,
        netlist_sha256=prepared.request.coach.netlist_sha256,
        connectivity_snapshot=capture_connectivity_snapshot_if_available(
            project_id=prepared.request.project_id,
            observed=prepared.request.coach.observed,
            source_hashes=prepared.source_hashes,
            netlist_sha256=prepared.request.coach.netlist_sha256,
            context=prepared.request.connectivity_snapshot_context,
        ),
        project_policy_identity=prepared.request.project_policy_identity,
        native_netlist_evidence=prepared.request.native_netlist_report_evidence,
    )


def blocked_disposition_report(
    prepared: DesignLintEvaluationPreparation,
    candidates: DesignLintEvaluationCandidates,
    issue: str,
) -> DesignLintReport:
    """Explain an ambiguous fingerprint or an ignore that points at a different rule."""
    require_prepared_peer_coverage(prepared, candidates)
    request = prepared.request
    coverage = prepared.coverage
    source_identity = report_source_identity(prepared)
    netlist_candidate_source_scan = capture_protocol_candidate_report_source_scan(
        candidates.items,
        request.coach.observed,
        coverage.connector_coverage,
        request.coach.netlist_sha256,
    )
    thermal_pad_scope_source_scan = None
    if request.report_schema_version == PCB_THERMAL_PAD_SCOPE_REPORT_SCHEMA_VERSION:
        thermal_pad_scope_source_scan = capture_thermal_pad_scope_report_source_scan(
            candidates.items,
            netlist_candidate_source_scan,
            project_kind=request.coach.project_kind,
            project_manifest_sha256=source_identity.project_manifest_sha256,
            thermal_via_map=request.policy.pcb_thermal_via_map,
        )
    status_issue_projection = project_report_status_issues(
        (
            ReportStatusIssueGroup(
                messages=(issue,),
                cause_code="finding_disposition_blocked",
            ),
            ReportStatusIssueGroup(
                messages=prepared.peer_context_binding.issues,
                cause_code="peer_context_binding",
            ),
        )
    )
    return DesignLintReport(
        schema_version=request.report_schema_version,
        status="BLOCKED",
        project_id=source_identity.project_id,
        source_hashes=source_identity.source_hashes,
        netlist_sha256=source_identity.netlist_sha256,
        connectivity_snapshot=source_identity.connectivity_snapshot,
        project_manifest_sha256=source_identity.project_manifest_sha256,
        policy_path=source_identity.policy_path,
        policy_sha256=source_identity.policy_sha256,
        native_summary=request.coach.native_summary,
        native_status=request.coach.native_status,
        native_netlist_evidence=source_identity.native_netlist_evidence,
        rule_catalog=prepared.rule_modes.catalog,
        rule_overrides=tuple(prepared.rule_modes.overrides.values()),
        connector_coverage=coverage.connector_coverage,
        schematic_geometry=coverage.geometry,
        schematic_geometry_source=capture_schematic_geometry_report_source(
            request.schematic_geometry,
            request.coach.netlist_sha256,
        ),
        control_candidate_source_scan=capture_control_candidate_report_source_scan(
            candidates.items,
            coverage.control_input_bias,
            request.coach.netlist_sha256,
        ),
        i2c_pullup_candidate_scan=capture_i2c_pullup_candidate_report_source_scan(
            candidates.items,
            coverage.i2c_pullup_heuristic,
            request.coach.netlist_sha256,
        ),
        power_path_candidate_source_scan=capture_power_path_candidate_report_source_scan(
            candidates.items,
            candidates.mapped_check_runs,
            request.coach.netlist_sha256,
        ),
        power_sequence_candidate_source_scan=capture_power_sequence_candidate_report_source_scan(
            candidates.items,
            candidates.mapped_check_runs,
            request.coach.netlist_sha256,
            request.policy.power_sequence_map,
        ),
        oscillator_output_path_candidate_source_scan=(
            capture_oscillator_output_path_report_source_scan(
                candidates.items,
                candidates.mapped_check_runs,
                request.coach.netlist_sha256,
                request.policy.oscillator_output_path_map,
            )
        ),
        led_current_range_candidate_source_scan=capture_led_current_range_report_source_scan(
            candidates.items,
            candidates.mapped_check_runs,
            request.coach.netlist_sha256,
            request.policy.led_current_map,
            request.coach.observed,
        ),
        connector_scope_singleton_source_scan=capture_connector_scope_singleton_report_source_scan(
            candidates.items,
            request.coach.observed,
            coverage.connector_coverage,
            request.coach.netlist_sha256,
        ),
        protocol_candidate_source_scan=netlist_candidate_source_scan,
        pcb_thermal_pad_scope_source_scan=thermal_pad_scope_source_scan,
        pcb_drc_global_severity_source_scan=request.pcb_drc_global_severity_source_scan,
        pcb_dru_rule_report_source_scan=request.pcb_dru_rule_report_source_scan,
        pcb_drc_exclusion_report_source_scan=request.pcb_drc_exclusion_report_source_scan,
        i2c_address_coverage=coverage.i2c_address,
        external_protection_coverage=coverage.external_protection,
        crystal_network_coverage=coverage.crystal_network,
        regulator_feedback_coverage=coverage.regulator_feedback,
        signal_divider_coverage=coverage.signal_divider,
        rc_filter_coverage=coverage.rc_filter,
        connector_return_distribution=coverage.connector_return_distribution,
        pcb_decoupling=coverage.pcb_decoupling,
        pcb_component_inventory=coverage.pcb_component_inventory,
        pcb_protection_path=coverage.pcb_protection_path,
        pcb_track_width=coverage.pcb_track_width,
        pcb_reference_plane=coverage.pcb_reference_plane,
        pcb_switching_loop=coverage.pcb_switching_loop,
        pcb_differential_pair_rules=coverage.pcb_differential_pair,
        pcb_signal_path_rules=coverage.pcb_signal_path,
        pcb_keepout_coverage=coverage.pcb_keepout,
        pcb_rf_module_antenna_coverage=coverage.pcb_rf_module_antenna,
        pcb_touch_pad_clearance_coverage=coverage.pcb_touch_pad_clearance,
        pcb_thermal_via_coverage=coverage.pcb_thermal_via,
        stm32_pin_map_coverage=coverage.stm32_pin_map,
        control_input_bias_coverage=coverage.control_input_bias,
        i2c_pullup_heuristic_coverage=coverage.i2c_pullup_heuristic,
        connector_peer_pin_coverage=candidates.connector_peer_pin_coverage,
        component_peer_pin_coverage=candidates.component_peer_pin_coverage,
        digital_peer_voltage_coverage=candidates.digital_peer_voltage_coverage,
        usb_peer_reference_coverage=candidates.usb_peer_reference_coverage,
        serial_peer_reference_coverage=candidates.serial_peer_reference_coverage,
        i2c_peer_reference_coverage=candidates.i2c_peer_reference_coverage,
        spi_peer_reference_coverage=candidates.spi_peer_reference_coverage,
        can_peer_reference_coverage=candidates.can_peer_reference_coverage,
        rs485_peer_reference_coverage=candidates.rs485_peer_reference_coverage,
        mapped_check_runs=candidates.mapped_check_runs,
        same_voltage_power_input_sources=candidates.same_voltage_power_input_sources,
        next_actions=(
            (
                "Reload each affected SPI, USB-C, serial, digital-peer-voltage, or RS-485 context against the current electrical-contract source, then rerun design lint.",
            )
            if prepared.peer_context_binding.issues
            else ()
        ),
        status_basis=status_issue_projection.basis,
        issues=status_issue_projection.issues,
    )

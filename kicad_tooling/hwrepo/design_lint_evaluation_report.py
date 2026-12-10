"""Final REVIEW, block, and finding report assembly for design lint."""

from __future__ import annotations

from .design_lint_evaluation_types import (
    DesignLintEvaluationReportInput,
)
from .design_lint_report_models import DesignLintReport
from .design_lint_report_status_models import (
    ReportStatusIssueGroup,
    project_report_status_issues,
)
from .design_lint_report_status_resolution import (
    ReportStatusResolutionInput,
    resolve_design_lint_report_status,
)
from .pcb_keepout_models import (
    PcbKeepoutCoverageReport,
)
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport


def assemble_design_lint_report(
    context: DesignLintEvaluationReportInput,
) -> DesignLintReport:
    """Apply source-bound coverage disposition and assemble the typed report."""
    source_identity = context.source_identity
    project_id = source_identity.project_id
    netlist_sha256 = source_identity.netlist_sha256
    rule_modes = context.rule_modes
    catalog = rule_modes.catalog
    source_hashes = source_identity.source_hashes
    findings = context.disposition.findings
    coverage = context.coverage
    candidate_results = context.candidate_results
    geometry_coverage = coverage.geometry
    component_role_resolution = context.component_role_resolution
    complementary_alias_resolution = context.complementary_alias_resolution
    i2c_address_coverage = coverage.i2c_address
    external_protection_coverage = coverage.external_protection
    crystal_network_coverage = coverage.crystal_network
    regulator_feedback_coverage = coverage.regulator_feedback
    signal_divider_coverage = coverage.signal_divider
    rc_filter_coverage = coverage.rc_filter
    connector_return_distribution_coverage = coverage.connector_return_distribution
    pcb_decoupling_coverage = coverage.pcb_decoupling
    pcb_component_inventory_coverage = coverage.pcb_component_inventory
    pcb_protection_path_coverage = coverage.pcb_protection_path
    pcb_track_width_coverage = coverage.pcb_track_width
    pcb_reference_plane_coverage = coverage.pcb_reference_plane
    pcb_switching_loop_coverage = coverage.pcb_switching_loop
    pcb_differential_pair_coverage = coverage.pcb_differential_pair
    pcb_signal_path_coverage = coverage.pcb_signal_path
    pcb_keepout_coverage = coverage.pcb_keepout
    pcb_rf_module_antenna_coverage = coverage.pcb_rf_module_antenna
    pcb_touch_pad_clearance_coverage = coverage.pcb_touch_pad_clearance
    pcb_thermal_via_coverage = coverage.pcb_thermal_via
    stm32_pin_map_coverage = coverage.stm32_pin_map
    mapped_check_runs = candidate_results.mapped_check_runs
    connector_coverage = coverage.connector_coverage
    connector_peer_pin_coverage = candidate_results.connector_peer_pin_coverage
    component_peer_pin_coverage = candidate_results.component_peer_pin_coverage
    digital_peer_voltage_coverage = candidate_results.digital_peer_voltage_coverage
    usb_peer_reference_coverage = candidate_results.usb_peer_reference_coverage
    serial_peer_reference_coverage = candidate_results.serial_peer_reference_coverage
    i2c_peer_reference_coverage = candidate_results.i2c_peer_reference_coverage
    spi_peer_reference_coverage = candidate_results.spi_peer_reference_coverage
    can_peer_reference_coverage = candidate_results.can_peer_reference_coverage
    rs485_peer_reference_coverage = candidate_results.rs485_peer_reference_coverage
    control_input_bias_coverage = coverage.control_input_bias
    i2c_pullup_heuristic_coverage = coverage.i2c_pullup_heuristic

    stale = context.disposition.stale_ignores
    peer_binding_issues = context.peer_context_binding.issues
    open_findings = tuple(item for item in findings if item.disposition == "OPEN")
    status = resolve_design_lint_report_status(
        ReportStatusResolutionInput(
            disposition=context.disposition,
            coverage=coverage,
            candidate_results=candidate_results,
            component_role_resolution=component_role_resolution,
            complementary_alias_resolution=complementary_alias_resolution,
            peer_context_binding=context.peer_context_binding,
        )
    )
    actions: tuple[str, ...] = ()
    display_only_issues: tuple[str, ...] = (
        (() if geometry_coverage.issue is None else (geometry_coverage.issue,))
        + i2c_address_coverage.issues
        + (() if i2c_address_coverage.issue is None else (i2c_address_coverage.issue,))
        + (
            ()
            if external_protection_coverage.issue is None
            else (external_protection_coverage.issue,)
        )
        + (() if crystal_network_coverage.issue is None else (crystal_network_coverage.issue,))
        + (
            ()
            if regulator_feedback_coverage.issue is None
            else (regulator_feedback_coverage.issue,)
        )
        + (() if signal_divider_coverage.issue is None else (signal_divider_coverage.issue,))
        + (() if rc_filter_coverage.issue is None else (rc_filter_coverage.issue,))
        + (
            ()
            if connector_return_distribution_coverage.issue is None
            else (connector_return_distribution_coverage.issue,)
        )
        + (() if pcb_decoupling_coverage.issue is None else (pcb_decoupling_coverage.issue,))
        + (
            ()
            if pcb_component_inventory_coverage.issue is None
            else (pcb_component_inventory_coverage.issue,)
        )
        + (
            ()
            if pcb_component_inventory_coverage.required_fitted_reference_coverage.issue is None
            else (pcb_component_inventory_coverage.required_fitted_reference_coverage.issue,)
        )
        + (
            ()
            if pcb_protection_path_coverage.issue is None
            else (pcb_protection_path_coverage.issue,)
        )
        + (() if pcb_track_width_coverage.issue is None else (pcb_track_width_coverage.issue,))
        + (
            ()
            if pcb_reference_plane_coverage.issue is None
            else (pcb_reference_plane_coverage.issue,)
        )
        + (
            ()
            if pcb_switching_loop_coverage.issue is None
            else (pcb_switching_loop_coverage.issue,)
        )
        + (
            ()
            if pcb_differential_pair_coverage.issue is None
            else (pcb_differential_pair_coverage.issue,)
        )
        + (() if pcb_signal_path_coverage.issue is None else (pcb_signal_path_coverage.issue,))
        + (
            ()
            if pcb_touch_pad_clearance_coverage.issue is None
            else (pcb_touch_pad_clearance_coverage.issue,)
        )
        + (() if pcb_thermal_via_coverage.issue is None else (pcb_thermal_via_coverage.issue,))
        + (() if stm32_pin_map_coverage.issue is None else (stm32_pin_map_coverage.issue,))
        + tuple(
            item.reason
            for item in mapped_check_runs
            if item.status == "BLOCKED" and item.reason is not None
        )
    )
    status_issue_projection = project_report_status_issues(
        (
            ReportStatusIssueGroup(
                messages=peer_binding_issues,
                cause_code="peer_context_binding",
            ),
            ReportStatusIssueGroup(
                messages=component_role_resolution.issues,
                cause_code="component_role_resolution",
            ),
            ReportStatusIssueGroup(
                messages=complementary_alias_resolution.issues,
                cause_code="complementary_alias_resolution",
            ),
            ReportStatusIssueGroup(messages=display_only_issues),
        )
    )
    issues = status_issue_projection.issues
    if any(item.status == "BLOCKED" for item in mapped_check_runs):
        actions += (
            "Restore a source-bound native netlist digest for each configured mapped topology check, then rerun design lint.",
        )
    if geometry_coverage.status in {"PARTIAL", "UNSUPPORTED"}:
        actions += (
            (
                "Review schematic geometry coverage; unsupported symbols or formats can hide "
                "additional near-miss candidates."
            ),
        )
    if geometry_coverage.status == "BLOCKED":
        actions += ("Repair source-bound schematic geometry evidence, then rerun design lint.",)
    if component_role_resolution.issues:
        actions += (
            "Refresh the project component role map against the exact native part, symbol, footprint, and pin inventory, then rerun design lint.",
        )
    if complementary_alias_resolution.issues:
        actions += (
            "Refresh the project complementary pin-function alias map against exact native symbol identities and pin functions, then rerun design lint.",
        )
    if peer_binding_issues:
        actions += (
            "Reload each affected SPI, USB-C, serial, digital-peer-voltage, or RS-485 context against the current electrical-contract source, then rerun design lint.",
        )
    if i2c_address_coverage.status == "INCOMPLETE":
        address_coverage_action = (
            "Review the I2C address-map coverage entries; resolve dynamic or incomplete address "
            "evidence before relying on collision results."
        )
        actions += (address_coverage_action,)
    if i2c_address_coverage.status == "BLOCKED":
        actions += ("Repair source-bound I2C address evidence, then rerun design lint.",)
    if external_protection_coverage.status == "BLOCKED":
        actions += ("Repair source-bound external-protection evidence, then rerun design lint.",)
    if crystal_network_coverage.status == "INCOMPLETE":
        actions += (
            (
                "Review the mapped crystal network identities, pin assignments, DNP state, and "
                "capacitance values against the project requirement."
            ),
        )
    if crystal_network_coverage.status == "BLOCKED":
        actions += ("Repair source-bound crystal network evidence, then rerun design lint.",)
    if regulator_feedback_coverage.status == "INCOMPLETE":
        feedback_coverage_action = (
            "Review mapped regulator identities, feedback pin assignments, fitted divider parts, "
            "and nominal setpoint against the project requirement."
        )
        actions += (feedback_coverage_action,)
    if regulator_feedback_coverage.status == "BLOCKED":
        actions += ("Repair source-bound regulator feedback evidence, then rerun design lint.",)
    if signal_divider_coverage.status == "INCOMPLETE":
        actions += (
            (
                "Review mapped signal-divider identities, pin assignments, fitted state, and nominal "
                "input range against the project requirement."
            ),
        )
    if signal_divider_coverage.status == "BLOCKED":
        actions += ("Repair source-bound signal-divider evidence, then rerun design lint.",)
    if rc_filter_coverage.status == "INCOMPLETE":
        actions += (
            (
                "Review mapped RC filter identities, pin assignments, fitted state, passive values, "
                "and any unlisted parallel components against the project requirement."
            ),
        )
    if rc_filter_coverage.status == "BLOCKED":
        actions += ("Repair source-bound RC filter evidence, then rerun design lint.",)
    if connector_return_distribution_coverage.status == "INCOMPLETE":
        actions += (
            (
                "Complete connector interface coverage and assign each mapped interface pin an "
                "explicit signal, return, supply, shield, or other role before relying on the "
                "return-distribution threshold."
            ),
        )
    if connector_return_distribution_coverage.status == "BLOCKED":
        actions += (
            (
                "Repair source-bound connector coverage or interface-catalog evidence, then rerun "
                "design lint."
            ),
        )
    if (
        connector_peer_pin_coverage is not None
        and connector_peer_pin_coverage.status == "INCOMPLETE_PIN_INVENTORY"
    ):
        actions += (
            "Review exact-symbol connector peer coverage and restore complete native pin-number inventories for the listed references before relying on open-pin comparisons.",
        )
    if pcb_decoupling_coverage.status == "BLOCKED":
        actions += ("Repair source-bound PCB geometry evidence, then rerun design lint.",)
    if pcb_component_inventory_coverage.status == "BLOCKED":
        actions += ("Restore the exact native PCB footprint inventory and rerun design lint.",)
    if pcb_decoupling_coverage.status == "INCOMPLETE":
        actions += (
            "Review mapped IC and capacitor pad identities, fitted state, copper paths, and the project-authored distance limit.",
        )
    if pcb_protection_path_coverage.status == "BLOCKED":
        actions += ("Repair source-bound PCB protection-path evidence, then rerun design lint.",)
    if pcb_protection_path_coverage.status == "INCOMPLETE":
        actions += (
            "Review mapped connector and protector pad identities, native copper connectivity, and the project-authored distance or via-count limits.",
        )
    if pcb_track_width_coverage.status == "BLOCKED":
        actions += ("Repair source-bound PCB geometry evidence, then rerun design lint.",)
    if pcb_track_width_coverage.status == "INCOMPLETE":
        actions += (
            "Review mapped track-width coverage; a zone-only or unrouted net needs an explicit project decision.",
        )
    if pcb_reference_plane_coverage.status == "BLOCKED":
        actions += ("Repair source-bound PCB geometry evidence, then rerun design lint.",)
    if pcb_reference_plane_coverage.status == "INCOMPLETE":
        actions += (
            "Review mapped reference-plane route coverage; supported straight segments and native filled-zone contours are required.",
        )
    if pcb_switching_loop_coverage.status == "BLOCKED":
        actions += ("Repair source-bound PCB stack and copper evidence, then rerun design lint.",)
    if pcb_switching_loop_coverage.status == "INCOMPLETE":
        actions += (
            "Review the exact switching-loop pad order, authored area proxy limit, fitted state, and shared filled return-plane island.",
        )
    if pcb_differential_pair_coverage.status == "BLOCKED":
        actions += ("Repair source-bound native DRC rule evidence, then rerun design lint.",)
    if pcb_differential_pair_coverage.status == "INCOMPLETE":
        actions += (
            "Review each authored differential-pair requirement against the exact active native DRC rule and supported KiCad pair names.",
        )
    if pcb_signal_path_coverage.status == "BLOCKED":
        actions += (
            "Restore source-bound native PCB and DRC evidence, then rerun signal-path lint.",
        )
    if pcb_signal_path_coverage.status == "INCOMPLETE":
        actions += (
            "Review each mapped signal path against its source-netlist endpoints, native copper component, and exact active KiCad DRC length or skew rule.",
        )
    if pcb_keepout_coverage.status == "BLOCKED":
        actions += ("Repair source-bound PCB keepout evidence, then rerun design lint.",)
    if pcb_keepout_coverage.status == "INCOMPLETE":
        actions += (
            "Review each named PCB keepout against its approved geometry, copper layers, and restriction settings.",
        )
    if pcb_rf_module_antenna_coverage.status == "BLOCKED":
        actions += (
            "Repair source-bound RF module and PCB placement evidence, then rerun design lint.",
        )
    if pcb_rf_module_antenna_coverage.status == "INCOMPLETE":
        actions += (
            "Review each mapped RF module identity, fitted disposition, RF feed net, and placement-relative antenna keepout against its independent requirement.",
        )
    if pcb_touch_pad_clearance_coverage.status == "BLOCKED":
        actions += (
            "Restore the source-bound native touch-pad-to-filled-zone measurement and rerun design lint.",
        )
    if pcb_touch_pad_clearance_coverage.status == "INCOMPLETE":
        actions += (
            "Review each exact touch pad, reference net, copper layer, measured gap, and project-authored minimum clearance; resolve missing or mismatched evidence.",
        )
    if pcb_thermal_via_coverage.status == "BLOCKED":
        actions += (
            "Restore source-bound native PCB geometry for the configured thermal-via map, then rerun design lint.",
        )
    if pcb_thermal_via_coverage.status == "INCOMPLETE":
        actions += (
            "Review each mapped thermal pad's native connectivity, footprint, net, copper-layer via spans, and authored center-distance, count, diameter, and drill limits; geometry does not establish thermal adequacy.",
        )
    if stm32_pin_map_coverage.status == "BLOCKED":
        actions += ("Repair the CubeMX source or pin-map evidence, then rerun design lint.",)
    if stm32_pin_map_coverage.status == "INCOMPLETE":
        actions += (
            "Review each detected STM32 component and add a complete project-owned CubeMX pin map, or record a reasoned rule decision.",
        )
    if connector_coverage is not None and connector_coverage.status == "BLOCKED":
        actions += (
            "Recreate connector coverage from the current native netlist and project interface sources, then rerun design lint.",
        )
    if connector_coverage is not None and connector_coverage.status in {
        "UNASSESSED",
        "SCOPE_UNREVIEWED",
    }:
        actions += (
            (
                "Review the complete schematic connector inventory and record a project-owned "
                "connector_inventory_review basis, including an explicit no-interface decision "
                "when applicable."
            ),
        )
    elif connector_coverage is not None and connector_coverage.status in {
        "INCOMPLETE",
        "UNDECLARED",
    }:
        actions += (
            (
                "Complete connector interface coverage or record a reasoned not-applicable "
                "decision for each candidate reference."
            ),
        )
    if open_findings:
        actions += (
            (
                "Review each open finding against an independent pinout or design requirement; "
                "fix the source or record an exact, reasoned project-owned ignore."
            ),
        )
    if stale:
        actions += ("Remove or update stale ignores after reviewing the changed netlist evidence.",)
    return DesignLintReport(
        schema_version=context.schema_version,
        status=status,
        project_id=project_id,
        rule_catalog=catalog,
        source_hashes=source_hashes,
        netlist_sha256=netlist_sha256,
        connectivity_snapshot=source_identity.connectivity_snapshot,
        project_manifest_sha256=source_identity.project_manifest_sha256,
        policy_path=source_identity.policy_path,
        policy_sha256=source_identity.policy_sha256,
        native_summary=context.native_summary,
        native_status=context.native_status,
        native_netlist_evidence=source_identity.native_netlist_evidence,
        findings=tuple(findings),
        mapped_check_runs=mapped_check_runs,
        power_path_candidate_source_scan=context.power_path_candidate_source_scan,
        power_sequence_candidate_source_scan=context.power_sequence_candidate_source_scan,
        oscillator_output_path_candidate_source_scan=(
            context.oscillator_output_path_candidate_source_scan
        ),
        led_current_range_candidate_source_scan=context.led_current_range_candidate_source_scan,
        same_voltage_power_input_sources=candidate_results.same_voltage_power_input_sources,
        control_input_bias_coverage=control_input_bias_coverage,
        i2c_pullup_heuristic_coverage=i2c_pullup_heuristic_coverage,
        digital_peer_voltage_coverage=digital_peer_voltage_coverage,
        usb_peer_reference_coverage=usb_peer_reference_coverage,
        serial_peer_reference_coverage=serial_peer_reference_coverage,
        i2c_peer_reference_coverage=i2c_peer_reference_coverage,
        spi_peer_reference_coverage=spi_peer_reference_coverage,
        can_peer_reference_coverage=can_peer_reference_coverage,
        rs485_peer_reference_coverage=rs485_peer_reference_coverage,
        connector_peer_pin_coverage=connector_peer_pin_coverage,
        component_peer_pin_coverage=component_peer_pin_coverage,
        connector_coverage=connector_coverage,
        connector_scope_singleton_source_scan=context.connector_scope_singleton_source_scan,
        protocol_candidate_source_scan=context.netlist_candidate_source_scan,
        pcb_thermal_pad_scope_source_scan=context.pcb_thermal_pad_scope_source_scan,
        pcb_drc_global_severity_source_scan=context.pcb_drc_global_severity_source_scan,
        pcb_dru_rule_report_source_scan=context.pcb_dru_rule_report_source_scan,
        pcb_drc_exclusion_report_source_scan=context.pcb_drc_exclusion_report_source_scan,
        stm32_pin_map_coverage=stm32_pin_map_coverage,
        schematic_geometry=geometry_coverage,
        schematic_geometry_source=context.schematic_geometry_source,
        control_candidate_source_scan=context.control_candidate_source_scan,
        i2c_pullup_candidate_scan=context.i2c_pullup_candidate_scan,
        i2c_address_coverage=i2c_address_coverage,
        external_protection_coverage=external_protection_coverage,
        crystal_network_coverage=crystal_network_coverage,
        regulator_feedback_coverage=regulator_feedback_coverage,
        signal_divider_coverage=signal_divider_coverage,
        rc_filter_coverage=rc_filter_coverage,
        connector_return_distribution=connector_return_distribution_coverage,
        pcb_decoupling=pcb_decoupling_coverage,
        pcb_component_inventory=pcb_component_inventory_coverage,
        pcb_protection_path=pcb_protection_path_coverage,
        pcb_track_width=pcb_track_width_coverage,
        pcb_reference_plane=pcb_reference_plane_coverage,
        pcb_switching_loop=pcb_switching_loop_coverage,
        pcb_differential_pair_rules=pcb_differential_pair_coverage,
        pcb_signal_path_rules=pcb_signal_path_coverage,
        pcb_keepout_coverage=pcb_keepout_coverage or PcbKeepoutCoverageReport(),
        pcb_rf_module_antenna_coverage=(
            pcb_rf_module_antenna_coverage or PcbRfModuleAntennaCoverageReport()
        ),
        pcb_touch_pad_clearance_coverage=(
            pcb_touch_pad_clearance_coverage or PcbTouchPadClearanceCoverageReport()
        ),
        pcb_thermal_via_coverage=pcb_thermal_via_coverage,
        stale_ignores=stale,
        rule_overrides=tuple(rule_modes.overrides.values()),
        status_basis=status_issue_projection.basis,
        issues=issues,
        next_actions=actions,
    )

"""Ordered validation chain for source-bound design-lint reports."""

from __future__ import annotations

from typing import Self

from pydantic import model_validator

from .design_lint_report_catalog_validation import validate_catalogued_findings
from .design_lint_report_connector_coverage_validation import (
    validate_connector_peer_pin_coverage,
    validate_report_connector_coverage_source,
)
from .design_lint_report_connector_return_evidence import (
    connector_return_coverage_evidence_from_report,
)
from .design_lint_report_control_candidate_validation import (
    ControlCandidateReportValidationInput,
    validate_control_candidate_report_sources,
)
from .design_lint_report_digital_peer_voltage_validation import (
    validate_digital_peer_voltage_findings,
)
from .design_lint_report_evidence_validation import (
    ConnectorScopeSingletonReportEvidence as ScopeSingletonReportEvidence,
)
from .design_lint_report_evidence_validation import (
    HeuristicCoverageEvidence,
    NetlistCoverageEvidence,
    ReportFindingContext,
    ReportSourceIdentityEvidence,
    SourceBoundEvidenceValidationInput,
    validate_source_bound_evidence,
)
from .design_lint_report_i2c_pullup_validation import (
    I2cPullupCandidateReportValidationInput,
    validate_i2c_pullup_candidate_report_sources,
)
from .design_lint_report_native_evidence_model import DesignLintReportNativeEvidenceModel
from .design_lint_report_pcb_coverage_evidence import pcb_coverage_evidence_from_report
from .design_lint_report_pcb_drc_rule_coverage_evidence import (
    pcb_drc_rule_coverage_evidence_from_report,
)
from .design_lint_report_pcb_evidence_validation import validate_pcb_source_consistency
from .design_lint_report_peer_coverage_validation import (
    PeerCoverageReportContext,
    PeerCoverageValidationInput,
    PeerRuleCoverageEvidence,
    ProtocolPeerReferenceEvidence,
    validate_peer_coverage,
)
from .design_lint_report_policy_identity import project_policy_identity_from_report_fields
from .design_lint_report_policy_validation import (
    ReportPolicySemanticsValidationInput,
    validate_report_policy_semantics,
)
from .design_lint_report_schematic_evidence_validation import (
    SchematicGeometrySourceRowsValidationInput,
    validate_schematic_geometry_finding_count,
    validate_schematic_geometry_source_identity,
    validate_schematic_geometry_source_rows,
)
from .design_lint_report_source_replay_model import validate_report_source_replay
from .design_lint_report_status_evidence import (
    DesignLintResolvedCoverage,
    DesignLintStatusEvidence,
)
from .design_lint_report_status_validation import (
    ReportStatusValidationInput,
    report_schema_is_at_least,
    validate_report_status,
)
from .design_lint_report_stm32_evidence_validation import (
    Stm32ReportEvidenceValidationInput,
    validate_stm32_pin_map_findings,
    validate_stm32_pin_map_source_identity,
)


class DesignLintReportValidationModel(DesignLintReportNativeEvidenceModel):
    """Run report validators in source-bound evidence order."""

    @model_validator(mode="after")
    def named_variant_probe_identity_is_bound(self) -> Self:
        """Bind named-variant receipts to report sources and captured bytes."""
        if not report_schema_is_at_least(self.schema_version, 15):
            return self
        coverage = self.pcb_component_inventory.variant_population
        if coverage.status != "COMPLETE":
            return self
        if (
            coverage.board_variant_presence_snapshot_path is None
            or coverage.board_variant_presence_snapshot_sha256 is None
        ):
            raise ValueError(
                "Design-lint report schema v15-v23 needs the variant presence snapshot"
            )
        for label, path, sha256 in (
            ("project", coverage.project_path, coverage.project_sha256),
            ("schematic", coverage.schematic_path, coverage.schematic_sha256),
            ("board", coverage.board_path, coverage.board_sha256),
        ):
            if path is None or sha256 is None or self.source_hashes.get(path) != sha256:
                raise ValueError(f"Named-variant {label} identity must match report source hashes")
        return self

    @model_validator(mode="after")
    def findings_are_catalogued(self) -> Self:
        validate_source_bound_evidence(
            SourceBoundEvidenceValidationInput(
                source_identity=ReportSourceIdentityEvidence(
                    project_id=self.project_id,
                    source_hashes=self.source_hashes,
                    netlist_sha256=self.netlist_sha256,
                    connectivity_snapshot=self.connectivity_snapshot,
                    project_policy_identity=project_policy_identity_from_report_fields(
                        project_id=self.project_id,
                        project_manifest_sha256=self.project_manifest_sha256,
                        policy_path=self.policy_path,
                        policy_sha256=self.policy_sha256,
                    ),
                    native_netlist_evidence=self.native_netlist_evidence,
                ),
                finding_context=ReportFindingContext(
                    findings=self.findings,
                    complete=self.status != "BLOCKED" or bool(self.findings),
                    schema_version=self.schema_version,
                ),
                netlist_coverage=NetlistCoverageEvidence(
                    i2c_address=self.i2c_address_coverage,
                    external_protection=self.external_protection_coverage,
                    crystal_network=self.crystal_network_coverage,
                    regulator_feedback=self.regulator_feedback_coverage,
                    signal_divider=self.signal_divider_coverage,
                    rc_filter=self.rc_filter_coverage,
                ),
                connector_return=connector_return_coverage_evidence_from_report(self),
                pcb_coverage=pcb_coverage_evidence_from_report(self),
                pcb_drc_rule_coverage=pcb_drc_rule_coverage_evidence_from_report(self),
                heuristic_coverage=HeuristicCoverageEvidence(
                    control_input_bias=self.control_input_bias_coverage,
                    i2c_pullup=self.i2c_pullup_heuristic_coverage,
                ),
                mapped_check_runs=self.mapped_check_runs,
                same_voltage_power_input_sources=self.same_voltage_power_input_sources,
                power_path_candidate_source_scan=self.power_path_candidate_source_scan,
                power_sequence_candidate_source_scan=self.power_sequence_candidate_source_scan,
                oscillator_source_scan=self.oscillator_output_path_candidate_source_scan,
                led_current_source_scan=self.led_current_range_candidate_source_scan,
                connector_scope_singleton=ScopeSingletonReportEvidence(
                    self.connector_coverage,
                    self.connector_scope_singleton_source_scan,
                ),
                component_map_identity_required=report_schema_is_at_least(self.schema_version, 10),
                external_protection_map_identity_required=report_schema_is_at_least(
                    self.schema_version, 11
                ),
                include_i2c_unmapped_findings=report_schema_is_at_least(self.schema_version, 16),
                require_i2c_unmapped_scan=(
                    report_schema_is_at_least(self.schema_version, 16) and self.status != "BLOCKED"
                ),
            ),
        )
        validate_schematic_geometry_source_identity(
            self.schematic_geometry,
            source_hashes=self.source_hashes,
            report_netlist_sha256=self.netlist_sha256,
        )
        validate_schematic_geometry_finding_count(
            self.schematic_geometry,
            self.findings,
            complete=self.status != "BLOCKED" or bool(self.findings),
        )
        validate_schematic_geometry_source_rows(
            SchematicGeometrySourceRowsValidationInput(
                coverage=self.schematic_geometry,
                source=self.schematic_geometry_source,
                findings=self.findings,
                report_netlist_sha256=self.netlist_sha256,
                require_source_rows=report_schema_is_at_least(self.schema_version, 34),
                findings_complete=self.status != "BLOCKED" or bool(self.findings),
            )
        )
        validate_i2c_pullup_candidate_report_sources(
            I2cPullupCandidateReportValidationInput(
                findings=self.findings,
                source_scan=self.i2c_pullup_candidate_scan,
                coverage=self.i2c_pullup_heuristic_coverage,
                report_netlist_sha256=self.netlist_sha256,
                require_source_scan=report_schema_is_at_least(self.schema_version, 35),
                findings_complete=self.status != "BLOCKED" or bool(self.findings),
            )
        )
        validate_control_candidate_report_sources(
            ControlCandidateReportValidationInput(
                findings=self.findings,
                source_scan=self.control_candidate_source_scan,
                coverage=self.control_input_bias_coverage,
                report_netlist_sha256=self.netlist_sha256,
                schema_version=self.schema_version,
                require_source_scan=report_schema_is_at_least(self.schema_version, 36),
                findings_complete=self.status != "BLOCKED" or bool(self.findings),
            )
        )
        stm32_report_validation = Stm32ReportEvidenceValidationInput(
            coverage=self.stm32_pin_map_coverage,
            source_hashes=self.source_hashes,
            report_netlist_sha256=self.netlist_sha256,
            findings=self.findings,
            findings_complete=self.status != "BLOCKED" or bool(self.findings),
            require_candidate_projection=report_schema_is_at_least(self.schema_version, 39),
        )
        validate_stm32_pin_map_source_identity(stm32_report_validation)
        validate_stm32_pin_map_findings(stm32_report_validation)
        validate_peer_coverage(
            PeerCoverageValidationInput(
                report_context=PeerCoverageReportContext(
                    netlist_sha256=self.netlist_sha256,
                    findings=self.findings,
                    findings_complete=self.status != "BLOCKED" or bool(self.findings),
                ),
                rule_coverage=PeerRuleCoverageEvidence(
                    component_peer_pin=self.component_peer_pin_coverage,
                ),
                protocol_references=ProtocolPeerReferenceEvidence(
                    usb=self.usb_peer_reference_coverage,
                    serial=self.serial_peer_reference_coverage,
                    i2c=self.i2c_peer_reference_coverage,
                    spi=self.spi_peer_reference_coverage,
                    can=self.can_peer_reference_coverage,
                    rs485=self.rs485_peer_reference_coverage,
                ),
                require_usb_candidate_sources=report_schema_is_at_least(self.schema_version, 22),
                require_serial_candidate_sources=report_schema_is_at_least(self.schema_version, 18),
                require_i2c_candidate_sources=report_schema_is_at_least(self.schema_version, 21),
                require_spi_candidate_sources=report_schema_is_at_least(self.schema_version, 21),
                require_can_candidate_sources=report_schema_is_at_least(self.schema_version, 19),
                require_rs485_candidate_sources=report_schema_is_at_least(self.schema_version, 20),
                require_component_assignment_outlier_sources=report_schema_is_at_least(
                    self.schema_version, 26
                ),
                require_component_power_input_divergence_sources=(
                    report_schema_is_at_least(self.schema_version, 32)
                ),
                require_component_unconnected_sources=report_schema_is_at_least(
                    self.schema_version, 38
                ),
                component_peer_pin_source_schema_version=self.schema_version,
            )
        )
        validate_digital_peer_voltage_findings(
            self.digital_peer_voltage_coverage,
            self.findings,
            self.netlist_sha256,
            complete=self.status != "BLOCKED" or bool(self.findings),
            require_source_rows=report_schema_is_at_least(self.schema_version, 17),
        )
        validate_connector_peer_pin_coverage(
            netlist_sha256=self.netlist_sha256,
            findings=self.findings,
            findings_complete=self.status != "BLOCKED" or bool(self.findings),
            connector_peer_pin_coverage=self.connector_peer_pin_coverage,
            require_all_open_source_rows=report_schema_is_at_least(self.schema_version, 23),
            require_assignment_outlier_source_rows=report_schema_is_at_least(
                self.schema_version, 24
            ),
            require_numeric_open_source_rows=report_schema_is_at_least(self.schema_version, 25),
            require_repeated_function_source_rows=report_schema_is_at_least(
                self.schema_version, 27
            ),
            require_passive_return_source_rows=report_schema_is_at_least(self.schema_version, 28),
            require_named_divergence_source_rows=report_schema_is_at_least(self.schema_version, 29),
            require_named_all_open_source_rows=report_schema_is_at_least(self.schema_version, 30),
            require_peer_pin_divergence_source_rows=report_schema_is_at_least(
                self.schema_version, 31
            ),
            require_footprint_peer_pin_source_rows=report_schema_is_at_least(
                self.schema_version, 46
            ),
            require_footprint_peer_open_outlier_source_rows=report_schema_is_at_least(
                self.schema_version, 47
            ),
            require_named_footprint_open_outlier_source_rows=report_schema_is_at_least(
                self.schema_version, 48
            ),
            schema_version=self.schema_version,
        )
        validate_report_connector_coverage_source(
            netlist_sha256=self.netlist_sha256,
            connector_coverage=self.connector_coverage,
            project_manifest_sha256=self.project_manifest_sha256,
            schema_version=self.schema_version,
        )
        validate_pcb_source_consistency(
            (
                self.pcb_component_inventory,
                self.pcb_decoupling,
                self.pcb_differential_pair_rules,
                self.pcb_keepout_coverage,
                self.pcb_protection_path,
                self.pcb_reference_plane,
                self.pcb_rf_module_antenna_coverage,
                self.pcb_signal_path_rules,
                self.pcb_switching_loop,
                self.pcb_touch_pad_clearance_coverage,
                self.pcb_track_width,
                self.pcb_thermal_via_coverage,
            ),
            drc_reports=(
                self.pcb_differential_pair_rules,
                self.pcb_signal_path_rules,
            ),
            source_hashes=self.source_hashes,
            report_netlist_sha256=self.netlist_sha256,
            netlist_reports=(
                self.pcb_component_inventory,
                self.pcb_decoupling,
                self.pcb_keepout_coverage,
                self.pcb_protection_path,
                self.pcb_reference_plane,
                self.pcb_rf_module_antenna_coverage,
                self.pcb_switching_loop,
                self.pcb_touch_pad_clearance_coverage,
                self.pcb_track_width,
                self.pcb_thermal_via_coverage,
            ),
        )
        validate_catalogued_findings(
            rule_catalog=self.rule_catalog,
            findings=self.findings,
        )
        validate_report_policy_semantics(
            ReportPolicySemanticsValidationInput(
                rule_catalog=self.rule_catalog,
                findings=self.findings,
                rule_overrides=self.rule_overrides,
                stale_ignores=self.stale_ignores,
            )
        )
        validate_report_status(
            ReportStatusValidationInput(
                schema_version=self.schema_version,
                status=self.status,
                project_id=self.project_id,
                source_hashes=self.source_hashes,
                findings=self.findings,
                stale_ignores=self.stale_ignores,
                status_evidence=DesignLintStatusEvidence(
                    coverage=DesignLintResolvedCoverage(
                        geometry=self.schematic_geometry,
                        i2c_address=self.i2c_address_coverage,
                        external_protection=self.external_protection_coverage,
                        crystal_network=self.crystal_network_coverage,
                        regulator_feedback=self.regulator_feedback_coverage,
                        signal_divider=self.signal_divider_coverage,
                        rc_filter=self.rc_filter_coverage,
                        connector_return_distribution=self.connector_return_distribution,
                        connector_coverage=self.connector_coverage,
                        pcb_decoupling=self.pcb_decoupling,
                        pcb_component_inventory=self.pcb_component_inventory,
                        pcb_protection_path=self.pcb_protection_path,
                        pcb_track_width=self.pcb_track_width,
                        pcb_reference_plane=self.pcb_reference_plane,
                        pcb_switching_loop=self.pcb_switching_loop,
                        pcb_differential_pair=self.pcb_differential_pair_rules,
                        pcb_signal_path=self.pcb_signal_path_rules,
                        pcb_keepout=self.pcb_keepout_coverage,
                        pcb_rf_module_antenna=self.pcb_rf_module_antenna_coverage,
                        pcb_touch_pad_clearance=self.pcb_touch_pad_clearance_coverage,
                        pcb_thermal_via=self.pcb_thermal_via_coverage,
                        stm32_pin_map=self.stm32_pin_map_coverage,
                        control_input_bias=self.control_input_bias_coverage,
                        i2c_pullup_heuristic=self.i2c_pullup_heuristic_coverage,
                    ),
                    connector_peer_pin_coverage=self.connector_peer_pin_coverage,
                    mapped_check_runs=self.mapped_check_runs,
                ),
                status_basis=self.status_basis,
                issues=self.issues,
            )
        )
        return self

    @model_validator(mode="after")
    def source_candidate_rows_are_bound(self) -> Self:
        """Replay all retained netlist candidate rows after primary report validation."""
        validate_report_source_replay(self)
        return self

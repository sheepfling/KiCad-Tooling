"""Typed source-bound design-lint reconciliation records."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .design_lint_connectivity_snapshot_models import (
    DesignLintConnectivityChange,
    DesignLintPinMetadataChange,
)
from .design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_path_digest_inventory,
)

DesignLintReportEvidenceField = Literal[
    "can_peer_reference_coverage",
    "component_peer_pin_coverage",
    "connectivity_snapshot",
    "connector_coverage",
    "connector_peer_pin_coverage",
    "connector_return_distribution",
    "control_candidate_source_scan",
    "control_input_bias_coverage",
    "crystal_network_coverage",
    "digital_peer_voltage_coverage",
    "external_protection_coverage",
    "i2c_address_coverage",
    "i2c_peer_reference_coverage",
    "i2c_pullup_candidate_scan",
    "i2c_pullup_heuristic_coverage",
    "mapped_check_runs",
    "native_netlist_evidence",
    "next_actions",
    "oscillator_output_path_candidate_source_scan",
    "led_current_range_candidate_source_scan",
    "pcb_component_inventory",
    "pcb_decoupling",
    "pcb_differential_pair_rules",
    "power_path_candidate_source_scan",
    "power_sequence_candidate_source_scan",
    "pcb_keepout_coverage",
    "pcb_protection_path",
    "pcb_reference_plane",
    "pcb_rf_module_antenna_coverage",
    "pcb_signal_path_rules",
    "pcb_switching_loop",
    "pcb_thermal_via_coverage",
    "pcb_touch_pad_clearance_coverage",
    "pcb_track_width",
    "rc_filter_coverage",
    "regulator_feedback_coverage",
    "schema_version",
    "schematic_geometry",
    "schematic_geometry_source",
    "same_voltage_power_input_sources",
    "serial_peer_reference_coverage",
    "signal_divider_coverage",
    "status_basis",
    "stm32_pin_map_coverage",
    "usb_peer_reference_coverage",
    "rs485_peer_reference_coverage",
    "spi_peer_reference_coverage",
]


class DesignLintReportEvidenceChange(StrictModel):
    """Hash-bound change for one typed field in both input reports."""

    report_field: DesignLintReportEvidenceField
    baseline_sha256: Digest
    current_sha256: Digest

    @model_validator(mode="after")
    def field_digest_changed(self) -> DesignLintReportEvidenceChange:
        if self.baseline_sha256 == self.current_sha256:
            raise ValueError("Report evidence change must have different field digests")
        return self


class DesignLintFindingTransition(StrictModel):
    """One finding retained on both sides of a baseline comparison."""

    fingerprint: Digest
    kind: Literal["PERSISTING", "NEW", "NO_LONGER_REPORTED", "RECLASSIFIED"]
    baseline: DesignLintFinding | None = None
    current: DesignLintFinding | None = None

    @model_validator(mode="after")
    def transition_has_expected_sides(self) -> DesignLintFindingTransition:
        if self.kind == "NEW" and (self.baseline is not None or self.current is None):
            raise ValueError("A new finding must have only current evidence")
        if self.kind == "NO_LONGER_REPORTED" and (
            self.baseline is None or self.current is not None
        ):
            raise ValueError("A no-longer-reported finding must have only baseline evidence")
        if self.kind in {"PERSISTING", "RECLASSIFIED"} and (
            self.baseline is None or self.current is None
        ):
            raise ValueError("A continuing finding must retain baseline and current evidence")
        if any(
            item is not None and item.fingerprint != self.fingerprint
            for item in (self.baseline, self.current)
        ):
            raise ValueError("Transition fingerprint must match its retained finding evidence")
        if self.kind == "PERSISTING" and self.baseline != self.current:
            raise ValueError(
                "A persisting finding must have identical baseline and current records"
            )
        if self.kind == "RECLASSIFIED" and self.baseline == self.current:
            raise ValueError("A reclassified finding must record a changed finding record")
        return self


class DesignLintReconciliationReport(StrictModel):
    """Finding deltas with both source-bound reports' evidence preserved."""

    schema_version: Literal["1", "2", "3", "4"] = "4"
    lane: Literal["DESIGN_LINT_RECONCILIATION"] = "DESIGN_LINT_RECONCILIATION"
    status: Literal["UNCHANGED", "REVIEW", "BLOCKED"]
    build_authorized: Literal[False] = False
    baseline_project_id: Identifier
    current_project_id: Identifier
    baseline_report_sha256: Digest
    current_report_sha256: Digest
    baseline_status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]
    current_status: Literal["PASS", "REVIEW", "FAIL", "BLOCKED"]
    baseline_native_status: Literal["PASS", "FAIL"] | None = None
    current_native_status: Literal["PASS", "FAIL"] | None = None
    baseline_native_summary: str | None = None
    current_native_summary: str | None = None
    baseline_project_manifest_sha256: Digest | None = None
    current_project_manifest_sha256: Digest | None = None
    baseline_policy_path: RepositoryPath | None = None
    current_policy_path: RepositoryPath | None = None
    baseline_policy_sha256: Digest | None = None
    current_policy_sha256: Digest | None = None
    baseline_source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    current_source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    changed_source_paths: tuple[RepositoryPath, ...] = ()
    baseline_netlist_sha256: Digest | None = None
    current_netlist_sha256: Digest | None = None
    baseline_connectivity_sha256: Digest | None = None
    current_connectivity_sha256: Digest | None = None
    connectivity_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"] = (
        "UNAVAILABLE"
    )
    connectivity_changes: tuple[DesignLintConnectivityChange, ...] = ()
    pin_metadata_comparison: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE", "INCOMPATIBLE"] = (
        "UNAVAILABLE"
    )
    pin_metadata_changes: tuple[DesignLintPinMetadataChange, ...] = ()
    baseline_catalog_sha256: Digest | None = None
    current_catalog_sha256: Digest | None = None
    baseline_rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    current_rule_overrides: tuple[DesignLintRuleOverride, ...] = ()
    baseline_stale_ignores: tuple[DesignLintIgnore, ...] = ()
    current_stale_ignores: tuple[DesignLintIgnore, ...] = ()
    baseline_findings: tuple[DesignLintFinding, ...] = ()
    current_findings: tuple[DesignLintFinding, ...] = ()
    baseline_issues: tuple[NonEmptyText, ...] = ()
    current_issues: tuple[NonEmptyText, ...] = ()
    evidence_changes: tuple[DesignLintReportEvidenceChange, ...] = ()
    context_changes: tuple[NonEmptyText, ...] = ()
    transitions: tuple[DesignLintFindingTransition, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def freeze_source_identities(self) -> DesignLintReconciliationReport:
        object.__setattr__(
            self,
            "baseline_source_hashes",
            freeze_path_digest_inventory(self.baseline_source_hashes),
        )
        object.__setattr__(
            self,
            "current_source_hashes",
            freeze_path_digest_inventory(self.current_source_hashes),
        )
        return self

    @model_validator(mode="after")
    def evidence_change_fields_are_unique_and_ordered(
        self,
    ) -> DesignLintReconciliationReport:
        fields = tuple(item.report_field for item in self.evidence_changes)
        if fields != tuple(sorted(set(fields))):
            raise ValueError("Report evidence changes must have unique, sorted field names")
        if self.schema_version != "4" and fields:
            raise ValueError("Typed report evidence changes require reconciliation schema v4")
        return self

    @model_validator(mode="after")
    def status_matches_review_evidence(self) -> DesignLintReconciliationReport:
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked reconciliation must explain its evidence gap")
        if self.status != "BLOCKED" and self.issue is not None:
            raise ValueError("Only blocked reconciliation may carry an issue")
        changed = any(item.kind != "PERSISTING" for item in self.transitions)
        changed = (
            changed
            or bool(self.context_changes)
            or bool(self.evidence_changes)
            or bool(self.connectivity_changes)
            or bool(self.pin_metadata_changes)
        )
        if self.status == "UNCHANGED" and changed:
            raise ValueError("Unchanged reconciliation cannot contain finding or context changes")
        if self.status == "REVIEW" and not changed:
            raise ValueError("Review reconciliation must contain a finding or context change")
        if self.connectivity_comparison == "INCOMPATIBLE" and self.status != "BLOCKED":
            raise ValueError("Incompatible connectivity snapshots must block reconciliation")
        if self.pin_metadata_comparison == "INCOMPATIBLE" and self.status != "BLOCKED":
            raise ValueError("Incompatible pin metadata snapshots must block reconciliation")
        return self

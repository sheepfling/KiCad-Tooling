"""Typed source and coverage records for connector footprint-peer review."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .connector_footprint_named_open_report_models import (
    ConnectorFootprintNamedOpenCandidateSource,
)
from .model_primitives import (
    Digest,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    Reference,
    StrictModel,
)


class ConnectorFootprintPeerAssignmentSource(StrictModel):
    """One connector pin's exact native assignment in a peer candidate."""

    pin: Reference
    assignments: tuple[NetName, ...]


class ConnectorFootprintPeerPinCandidateSource(StrictModel):
    """Typed facts needed to rebuild one generic footprint-peer finding."""

    rule_id: Literal[
        "connector.footprint_peer_pin_assignment_divergence",
        "connector.footprint_peer_pin_open_outlier",
        "connector.footprint_peer_pin_all_open",
    ]
    value: NonEmptyText
    footprint: NonEmptyText
    pin_number: NonEmptyText
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText | None = None
    assignments: tuple[ConnectorFootprintPeerAssignmentSource, ...]
    symbols: tuple[NonEmptyText, ...]
    common_anchor_pin_numbers: tuple[NonEmptyText, ...]
    peer_assignment_group: NonEmptyText | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def candidate_source_is_well_formed(self) -> ConnectorFootprintPeerPinCandidateSource:
        pins = tuple(row.pin for row in self.assignments)
        if not pins or len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Footprint peer source rows require unique native pin identities")
        if len(self.symbols) < 2 or len({symbol.casefold() for symbol in self.symbols}) < 2:
            raise ValueError("Footprint peer findings require distinct native symbols")
        anchors = tuple(self.common_anchor_pin_numbers)
        if not anchors or len({anchor.casefold() for anchor in anchors}) != len(anchors):
            raise ValueError("Footprint peer findings require unique common assignment anchors")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped footprint-peer findings require their reviewed basis")
        if self.rule_id == "connector.footprint_peer_pin_assignment_divergence":
            if self.pin_electrical_type is not None:
                raise ValueError(
                    "Generic footprint divergence does not use electrical-type evidence"
                )
            if any(not row.assignments for row in self.assignments):
                raise ValueError("Footprint-peer divergence requires assigned peers")
            if len({row.assignments for row in self.assignments}) < 2:
                raise ValueError("Footprint-peer divergence requires different assignments")
        elif self.rule_id == "connector.footprint_peer_pin_open_outlier":
            if self.pin_electrical_type is None:
                raise ValueError(
                    "Footprint-peer open-outlier source requires native electrical type"
                )
            if not any(row.assignments for row in self.assignments) or all(
                row.assignments for row in self.assignments
            ):
                raise ValueError("Footprint-peer open outliers require assigned and open peers")
        else:
            if self.pin_electrical_type is not None:
                raise ValueError("Generic footprint all-open evidence has no electrical-type field")
            if any(row.assignments for row in self.assignments):
                raise ValueError("Footprint-peer all-open findings require unassigned peers")
        return self


class ConnectorFootprintPeerPinCoverage(StrictModel):
    """Applicability evidence for cross-symbol connector footprint candidates."""

    status: Literal[
        "NO_CANDIDATES",
        "INCOMPLETE_EVIDENCE",
        "NO_PEER_SCOPES",
        "NO_COMPARABLE_ASSIGNMENTS",
        "NO_SHARED_ASSIGNMENT_ANCHOR",
        "NO_DIVERGENT_ASSIGNMENTS",
        "PARTIALLY_EVALUATED",
        "EVALUATED",
    ]
    netlist_sha256: Digest
    candidate_group_count: NonNegativeCount
    incomplete_pin_inventory_group_count: NonNegativeCount
    incomplete_pin_metadata_group_count: NonNegativeCount
    differing_pin_metadata_group_count: NonNegativeCount = 0
    eligible_peer_group_count: NonNegativeCount
    peer_scope_group_count: NonNegativeCount
    evaluated_pin_group_count: NonNegativeCount
    compared_pin_group_count: NonNegativeCount
    common_assignment_pin_group_count: NonNegativeCount
    different_assignment_pin_group_count: NonNegativeCount
    unassigned_assignment_pin_group_count: NonNegativeCount
    ambiguous_assignment_pin_group_count: NonNegativeCount
    generic_different_assignment_pin_group_count: NonNegativeCount
    non_generic_different_assignment_pin_group_count: NonNegativeCount
    common_anchor_group_count: NonNegativeCount
    unanchored_different_assignment_pin_group_count: NonNegativeCount
    reviewed_unanchored_divergence_finding_count: NonNegativeCount = 0
    unreviewed_peer_assignment_scope_finding_count: NonNegativeCount = 0
    uncovered_peer_assignment_scope_finding_count: NonNegativeCount = 0
    divergence_finding_count: NonNegativeCount
    open_peer_pin_group_count: NonNegativeCount
    unanchored_open_peer_pin_group_count: NonNegativeCount
    open_outlier_finding_count: NonNegativeCount
    generic_open_outlier_finding_count: NonNegativeCount = 0
    all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_all_open_peer_pin_group_count: NonNegativeCount = 0
    all_open_finding_count: NonNegativeCount = 0
    named_signal_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_signal_divergence_pin_group_count: NonNegativeCount = 0
    named_signal_divergence_finding_count: NonNegativeCount = 0
    named_power_input_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_input_divergence_pin_group_count: NonNegativeCount = 0
    named_power_input_divergence_finding_count: NonNegativeCount = 0
    named_power_input_all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_input_all_open_peer_pin_group_count: NonNegativeCount = 0
    named_power_input_all_open_finding_count: NonNegativeCount = 0
    passive_supply_all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_passive_supply_all_open_peer_pin_group_count: NonNegativeCount = 0
    passive_supply_all_open_finding_count: NonNegativeCount = 0
    named_power_output_all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_output_all_open_peer_pin_group_count: NonNegativeCount = 0
    named_power_output_all_open_finding_count: NonNegativeCount = 0
    named_signal_all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_named_signal_all_open_peer_pin_group_count: NonNegativeCount = 0
    named_signal_all_open_finding_count: NonNegativeCount = 0
    named_power_output_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_output_divergence_pin_group_count: NonNegativeCount = 0
    named_power_output_divergence_finding_count: NonNegativeCount = 0
    named_passive_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_passive_divergence_pin_group_count: NonNegativeCount = 0
    named_passive_divergence_finding_count: NonNegativeCount = 0
    passive_return_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_passive_return_divergence_pin_group_count: NonNegativeCount = 0
    passive_return_divergence_finding_count: NonNegativeCount = 0
    footprint_peer_pin_candidate_sources: (
        tuple[ConnectorFootprintPeerPinCandidateSource, ...] | None
    ) = None
    footprint_named_open_outlier_candidate_sources: (
        tuple[ConnectorFootprintNamedOpenCandidateSource, ...] | None
    ) = None

    @model_validator(mode="after")
    def candidate_source_rows_match_finding_counts(self) -> ConnectorFootprintPeerPinCoverage:
        sources = self.footprint_peer_pin_candidate_sources
        if sources is not None:
            expected_counts = (
                (
                    "connector.footprint_peer_pin_assignment_divergence",
                    self.divergence_finding_count,
                    "Footprint divergence source rows must match the finding count",
                ),
                (
                    "connector.footprint_peer_pin_open_outlier",
                    self.generic_open_outlier_finding_count,
                    "Footprint open-outlier source rows must match the finding count",
                ),
                (
                    "connector.footprint_peer_pin_all_open",
                    self.all_open_finding_count,
                    "Footprint all-open source rows must match the finding count",
                ),
            )
            for rule_id, expected_count, error_message in expected_counts:
                actual_count = sum(source.rule_id == rule_id for source in sources)
                if actual_count != expected_count:
                    raise ValueError(error_message)
        named_open_sources = self.footprint_named_open_outlier_candidate_sources
        if named_open_sources is not None and (
            len(named_open_sources) + self.generic_open_outlier_finding_count
            != self.open_outlier_finding_count
        ):
            raise ValueError(
                "Named and generic footprint open-outlier source rows must match the finding count"
            )
        if self.generic_open_outlier_finding_count > self.open_outlier_finding_count:
            raise ValueError(
                "Generic footprint open-outliers cannot exceed all open-outlier findings"
            )
        return self

    @model_validator(mode="after")
    def coverage_counts_match_scope(self) -> ConnectorFootprintPeerPinCoverage:
        if (
            self.incomplete_pin_inventory_group_count
            + self.incomplete_pin_metadata_group_count
            + self.differing_pin_metadata_group_count
            + self.eligible_peer_group_count
            != self.candidate_group_count
        ):
            raise ValueError("Footprint alias groups must have one evidence outcome")
        if self.compared_pin_group_count != (
            self.common_assignment_pin_group_count + self.different_assignment_pin_group_count
        ):
            raise ValueError("Compared footprint alias pin groups must have one assignment state")
        if self.evaluated_pin_group_count != (
            self.compared_pin_group_count
            + self.unassigned_assignment_pin_group_count
            + self.ambiguous_assignment_pin_group_count
        ):
            raise ValueError(
                "Evaluated footprint alias pin groups must have one assignment outcome"
            )
        if self.peer_scope_group_count < self.common_anchor_group_count:
            raise ValueError("Footprint alias anchor scopes cannot exceed peer scopes")
        if self.different_assignment_pin_group_count != (
            self.generic_different_assignment_pin_group_count
            + self.non_generic_different_assignment_pin_group_count
        ):
            raise ValueError("Footprint alias differences must separate generic and named pins")
        if self.unanchored_different_assignment_pin_group_count > (
            self.generic_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored differences must be generic differing pin groups")
        if self.reviewed_unanchored_divergence_finding_count > (
            self.unanchored_different_assignment_pin_group_count
        ):
            raise ValueError("Reviewed unanchored findings must be eligible generic differences")
        if self.unreviewed_peer_assignment_scope_finding_count > (
            self.unanchored_different_assignment_pin_group_count
        ):
            raise ValueError("Unreviewed peer-scope findings must identify unanchored differences")
        if self.uncovered_peer_assignment_scope_finding_count > (
            self.unanchored_different_assignment_pin_group_count
            + self.unanchored_open_peer_pin_group_count
        ):
            raise ValueError(
                "Uncovered peer-scope findings must identify unanchored splits or partial assignments"
            )
        if self.divergence_finding_count + self.unanchored_different_assignment_pin_group_count != (
            self.generic_different_assignment_pin_group_count
        ):
            raise ValueError("Generic footprint alias differences must be anchored or unanchored")
        if self.unanchored_named_signal_divergence_pin_group_count > (
            self.named_signal_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored named signal divergences must be eligible differences")
        if (
            self.named_signal_divergence_finding_count
            + self.unanchored_named_signal_divergence_pin_group_count
            != self.named_signal_different_assignment_pin_group_count
        ):
            raise ValueError("Named signal differences must be anchored findings or unanchored")
        if self.unanchored_named_power_input_divergence_pin_group_count > (
            self.named_power_input_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored named power-input differences must be eligible")
        if (
            self.named_power_input_divergence_finding_count
            + self.unanchored_named_power_input_divergence_pin_group_count
            != self.named_power_input_different_assignment_pin_group_count
        ):
            raise ValueError(
                "Named power-input differences must be anchored findings or unanchored"
            )
        if self.unanchored_named_power_input_all_open_peer_pin_group_count > (
            self.named_power_input_all_open_peer_pin_group_count
        ):
            raise ValueError(
                "Unanchored named power-input all-open groups cannot exceed candidates"
            )
        if (
            self.named_power_input_all_open_finding_count
            + self.unanchored_named_power_input_all_open_peer_pin_group_count
            != self.named_power_input_all_open_peer_pin_group_count
        ):
            raise ValueError("Named power-input all-open groups must be anchored or unanchored")
        if self.unanchored_passive_supply_all_open_peer_pin_group_count > (
            self.passive_supply_all_open_peer_pin_group_count
        ):
            raise ValueError("Unanchored passive-supply all-open groups cannot exceed candidates")
        if (
            self.passive_supply_all_open_finding_count
            + self.unanchored_passive_supply_all_open_peer_pin_group_count
            != self.passive_supply_all_open_peer_pin_group_count
        ):
            raise ValueError("Passive-supply all-open groups must be anchored or unanchored")
        if self.unanchored_named_power_output_all_open_peer_pin_group_count > (
            self.named_power_output_all_open_peer_pin_group_count
        ):
            raise ValueError(
                "Unanchored named power-output all-open groups cannot exceed candidates"
            )
        if (
            self.named_power_output_all_open_finding_count
            + self.unanchored_named_power_output_all_open_peer_pin_group_count
            != self.named_power_output_all_open_peer_pin_group_count
        ):
            raise ValueError("Named power-output all-open groups must be anchored or unanchored")
        if self.unanchored_named_signal_all_open_peer_pin_group_count > (
            self.named_signal_all_open_peer_pin_group_count
        ):
            raise ValueError("Unanchored named signal all-open groups cannot exceed candidates")
        if (
            self.named_signal_all_open_finding_count
            + self.unanchored_named_signal_all_open_peer_pin_group_count
            != self.named_signal_all_open_peer_pin_group_count
        ):
            raise ValueError("Named signal all-open groups must be anchored or unanchored")
        if self.unanchored_named_power_output_divergence_pin_group_count > (
            self.named_power_output_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored named power-output differences must be eligible")
        if (
            self.named_power_output_divergence_finding_count
            + self.unanchored_named_power_output_divergence_pin_group_count
            != self.named_power_output_different_assignment_pin_group_count
        ):
            raise ValueError(
                "Named power-output differences must be anchored findings or unanchored"
            )
        if self.unanchored_named_passive_divergence_pin_group_count > (
            self.named_passive_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored named passive differences must be eligible")
        if (
            self.named_passive_divergence_finding_count
            + self.unanchored_named_passive_divergence_pin_group_count
            != self.named_passive_different_assignment_pin_group_count
        ):
            raise ValueError("Named passive differences must be anchored findings or unanchored")
        if self.unanchored_passive_return_divergence_pin_group_count > (
            self.passive_return_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored passive return differences must be eligible")
        if (
            self.passive_return_divergence_finding_count
            + self.unanchored_passive_return_divergence_pin_group_count
            != self.passive_return_different_assignment_pin_group_count
        ):
            raise ValueError("Passive return differences must be anchored findings or unanchored")
        if self.open_peer_pin_group_count > self.unassigned_assignment_pin_group_count:
            raise ValueError("Footprint alias open peers must have an unassigned peer contact")
        if self.unanchored_open_peer_pin_group_count > self.open_peer_pin_group_count:
            raise ValueError("Unanchored open peers cannot exceed open peer pin groups")
        if (
            self.open_outlier_finding_count + self.unanchored_open_peer_pin_group_count
            != self.open_peer_pin_group_count
        ):
            raise ValueError("Footprint alias open peers must be anchored or unanchored")
        if self.all_open_peer_pin_group_count > self.unassigned_assignment_pin_group_count:
            raise ValueError("All-open footprint alias peers must be unassigned pin groups")
        if self.unanchored_all_open_peer_pin_group_count > self.all_open_peer_pin_group_count:
            raise ValueError("Unanchored all-open peers cannot exceed all-open peer pin groups")
        if (
            self.all_open_finding_count + self.unanchored_all_open_peer_pin_group_count
            != self.all_open_peer_pin_group_count
        ):
            raise ValueError("All-open footprint aliases must be anchored or unanchored")

        incomplete_count = (
            self.incomplete_pin_inventory_group_count
            + self.incomplete_pin_metadata_group_count
            + self.unassigned_assignment_pin_group_count
            + self.ambiguous_assignment_pin_group_count
        )
        expected_status = (
            "NO_CANDIDATES"
            if self.candidate_group_count == 0
            else "INCOMPLETE_EVIDENCE"
            if self.eligible_peer_group_count == 0 and self.differing_pin_metadata_group_count == 0
            else "PARTIALLY_EVALUATED"
            if self.differing_pin_metadata_group_count > 0
            else "NO_PEER_SCOPES"
            if self.peer_scope_group_count == 0
            else "NO_COMPARABLE_ASSIGNMENTS"
            if self.evaluated_pin_group_count == 0
            else "NO_SHARED_ASSIGNMENT_ANCHOR"
            if (
                self.common_anchor_group_count == 0
                and self.reviewed_unanchored_divergence_finding_count == 0
            )
            else "PARTIALLY_EVALUATED"
            if incomplete_count > 0
            else "NO_DIVERGENT_ASSIGNMENTS"
            if (
                self.generic_different_assignment_pin_group_count
                + self.named_signal_different_assignment_pin_group_count
                + self.named_power_input_different_assignment_pin_group_count
                + self.named_power_output_different_assignment_pin_group_count
                + self.named_passive_different_assignment_pin_group_count
                + self.passive_return_different_assignment_pin_group_count
                + self.reviewed_unanchored_divergence_finding_count
                == 0
            )
            else "EVALUATED"
        )
        if self.status != expected_status:
            raise ValueError("Footprint alias peer status does not match its counts")
        return self

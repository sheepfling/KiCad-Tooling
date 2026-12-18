"""Typed coverage model for connector footprint-alias scans."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, NonNegativeCount, StrictModel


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
    all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_all_open_peer_pin_group_count: NonNegativeCount = 0
    all_open_finding_count: NonNegativeCount = 0
    unanchored_all_open_finding_count: NonNegativeCount = 0
    named_signal_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_signal_divergence_pin_group_count: NonNegativeCount = 0
    named_signal_divergence_finding_count: NonNegativeCount = 0
    unanchored_named_signal_divergence_finding_count: NonNegativeCount = 0
    named_power_input_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_input_divergence_pin_group_count: NonNegativeCount = 0
    unanchored_general_named_power_input_divergence_pin_group_count: NonNegativeCount = 0
    unanchored_general_named_power_input_divergence_finding_count: NonNegativeCount = 0
    named_power_input_divergence_finding_count: NonNegativeCount = 0
    unanchored_named_power_input_open_finding_count: NonNegativeCount = 0
    unanchored_named_power_output_open_finding_count: NonNegativeCount = 0
    unanchored_named_signal_open_finding_count: NonNegativeCount = 0
    named_power_input_all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_input_all_open_peer_pin_group_count: NonNegativeCount = 0
    named_power_input_all_open_finding_count: NonNegativeCount = 0
    named_power_output_all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_output_all_open_peer_pin_group_count: NonNegativeCount = 0
    named_power_output_all_open_finding_count: NonNegativeCount = 0
    named_signal_all_open_peer_pin_group_count: NonNegativeCount = 0
    unanchored_named_signal_all_open_peer_pin_group_count: NonNegativeCount = 0
    named_signal_all_open_finding_count: NonNegativeCount = 0
    unanchored_named_signal_all_open_finding_count: NonNegativeCount = 0
    named_power_output_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_power_output_divergence_pin_group_count: NonNegativeCount = 0
    named_power_output_divergence_finding_count: NonNegativeCount = 0
    unanchored_named_power_output_divergence_finding_count: NonNegativeCount = 0
    named_passive_different_assignment_pin_group_count: NonNegativeCount = 0
    unanchored_named_passive_divergence_pin_group_count: NonNegativeCount = 0
    named_passive_divergence_finding_count: NonNegativeCount = 0
    unanchored_named_passive_divergence_finding_count: NonNegativeCount = 0
    unanchored_named_return_all_open_finding_count: NonNegativeCount = 0
    named_return_all_open_finding_count: NonNegativeCount = 0
    named_return_different_assignment_pin_group_count: NonNegativeCount = 0
    named_return_divergence_finding_count: NonNegativeCount = 0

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
        if (
            self.unanchored_named_signal_divergence_finding_count
            != self.unanchored_named_signal_divergence_pin_group_count
        ):
            raise ValueError("Unanchored named signal groups must match review candidates")
        if self.unanchored_named_power_input_divergence_pin_group_count > (
            self.named_power_input_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored named power-input differences must be eligible")
        if self.unanchored_general_named_power_input_divergence_pin_group_count > (
            self.unanchored_named_power_input_divergence_pin_group_count
        ):
            raise ValueError("General named power-input differences must be unanchored")
        if self.unanchored_general_named_power_input_divergence_finding_count != (
            self.unanchored_general_named_power_input_divergence_pin_group_count
        ):
            raise ValueError("General unanchored power-input groups must match review candidates")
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
            + self.unanchored_named_signal_all_open_finding_count
            != self.named_signal_all_open_peer_pin_group_count
        ):
            raise ValueError("Named signal all-open groups must be anchored or unanchored")
        if (
            self.unanchored_named_signal_all_open_finding_count
            != self.unanchored_named_signal_all_open_peer_pin_group_count
        ):
            raise ValueError("Unanchored named signal groups must match candidate findings")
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
        if self.unanchored_named_power_output_divergence_finding_count != (
            self.unanchored_named_power_output_divergence_pin_group_count
        ):
            raise ValueError("Unanchored named power-output groups must match review candidates")
        if self.unanchored_named_passive_divergence_pin_group_count > (
            self.named_passive_different_assignment_pin_group_count
        ):
            raise ValueError("Unanchored named passive differences must be eligible")
        if (
            self.named_passive_divergence_finding_count
            + self.unanchored_named_passive_divergence_finding_count
            != self.named_passive_different_assignment_pin_group_count
        ):
            raise ValueError("Named passive differences must be anchored findings or unanchored")
        if (
            self.unanchored_named_passive_divergence_finding_count
            != self.unanchored_named_passive_divergence_pin_group_count
        ):
            raise ValueError("Unanchored named passive groups must match review candidates")
        if (
            self.named_return_divergence_finding_count
            != self.named_return_different_assignment_pin_group_count
        ):
            raise ValueError("Named return groups must match review candidates")
        if self.open_peer_pin_group_count > self.unassigned_assignment_pin_group_count:
            raise ValueError("Footprint alias open peers must have an unassigned peer contact")
        if self.unanchored_open_peer_pin_group_count > self.open_peer_pin_group_count:
            raise ValueError("Unanchored open peers cannot exceed open peer pin groups")
        if self.unanchored_named_power_input_open_finding_count > (
            self.unanchored_open_peer_pin_group_count
        ):
            raise ValueError("Unanchored named power-input opens must match open peer groups")
        if self.unanchored_named_power_output_open_finding_count > (
            self.unanchored_open_peer_pin_group_count
        ):
            raise ValueError("Unanchored named power-output opens must match open peer groups")
        if self.unanchored_named_signal_open_finding_count > (
            self.unanchored_open_peer_pin_group_count
        ):
            raise ValueError("Unanchored named signal opens must match open peer groups")
        if (
            self.open_outlier_finding_count + self.unanchored_open_peer_pin_group_count
            != self.open_peer_pin_group_count
        ):
            raise ValueError("Footprint alias open peers must be anchored or unanchored")
        if self.all_open_peer_pin_group_count > self.unassigned_assignment_pin_group_count:
            raise ValueError("All-open footprint alias peers must be unassigned pin groups")
        if self.unanchored_all_open_peer_pin_group_count > self.all_open_peer_pin_group_count:
            raise ValueError("Unanchored all-open peers cannot exceed all-open peer pin groups")
        if self.unanchored_all_open_finding_count > (self.unanchored_all_open_peer_pin_group_count):
            raise ValueError("Unanchored all-open findings cannot exceed unanchored peer groups")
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
                and self.unanchored_named_signal_divergence_finding_count == 0
                and self.unanchored_general_named_power_input_divergence_finding_count == 0
                and self.unanchored_named_power_output_divergence_finding_count == 0
                and self.unanchored_named_passive_divergence_finding_count == 0
                and self.named_return_divergence_finding_count == 0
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
                + self.named_return_different_assignment_pin_group_count
                + self.reviewed_unanchored_divergence_finding_count
                == 0
            )
            else "EVALUATED"
        )
        if self.status != expected_status:
            raise ValueError("Footprint alias peer status does not match its counts")
        return self

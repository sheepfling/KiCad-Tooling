"""Typed coverage models for connector peer-pin review."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import model_validator

from .connector_footprint_peer_pin_coverage_models import ConnectorFootprintPeerPinCoverage
from .connector_part_id_peer_models import ConnectorPartIdPeerPinCoverage
from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    Reference,
    StrictModel,
)

ConnectorPinRole = Literal["signal", "return", "supply", "shield", "other"]


class SimilarConnectorPinGroup(StrictModel):
    """Unreviewed repeated connector pin functions with differing schematic nets."""

    symbol: NonEmptyText
    function: NonEmptyText
    pins: Mapping[Reference, tuple[NetName, ...]]
    reviewed_role: ConnectorPinRole | None = None
    reviewed_voltage_domain: NonEmptyText | None = None
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()
    return_comparison_group: Identifier | None = None
    return_comparison_basis: tuple[NonEmptyText, ...] = ()
    supply_comparison_group: Identifier | None = None
    supply_comparison_basis: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def mapped_supply_has_domain(self) -> SimilarConnectorPinGroup:
        if (self.reviewed_role == "supply") != (self.reviewed_voltage_domain is not None):
            raise ValueError("Mapped supply connector groups require an exact voltage domain")
        if self.reviewed_voltage_domain is not None and self.reviewed_role != "supply":
            raise ValueError("Only mapped supply connector groups carry a voltage domain")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped connector comparisons need their reviewed group basis")
        if (self.return_comparison_group is None) != (not self.return_comparison_basis):
            raise ValueError("Scoped return comparisons need their reviewed group basis")
        if (self.supply_comparison_group is None) != (not self.supply_comparison_basis):
            raise ValueError("Scoped supply comparisons need their reviewed group basis")
        if self.return_comparison_group is not None and self.function != "ground/return":
            raise ValueError("Only return-pin comparisons carry a return comparison group")
        if self.supply_comparison_group is not None and self.reviewed_role != "supply":
            raise ValueError("Only mapped supply comparisons carry a supply comparison group")
        return self


class ConnectorPeerPinHeuristicCoverage(StrictModel):
    """Source-bound applicability counts for connector pin peer heuristics."""

    status: Literal[
        "NO_CONNECTOR_CANDIDATES",
        "NO_FITTED_CONNECTORS",
        "NO_EXACT_SYMBOL_PEERS",
        "NO_COMPARABLE_PIN_GROUPS",
        "INCOMPLETE_PIN_INVENTORY",
        "EVALUATED",
    ]
    netlist_sha256: Digest
    scope: NonEmptyText
    connector_candidate_count: NonNegativeCount
    fitted_connector_count: NonNegativeCount
    exact_symbol_peer_group_count: NonNegativeCount
    exact_symbol_pin_group_count: NonNegativeCount
    exact_symbol_pin_groups_with_unknown_function_count: NonNegativeCount
    exact_symbol_pin_groups_with_meaningful_functions_count: NonNegativeCount
    exact_symbol_pin_groups_with_common_assignment_count: NonNegativeCount
    exact_symbol_pin_groups_with_different_assignments_count: NonNegativeCount
    exact_symbol_pin_groups_all_unassigned_count: NonNegativeCount
    exact_symbol_pin_groups_with_open_assignment_count: NonNegativeCount
    part_id_alias_coverage: ConnectorPartIdPeerPinCoverage
    footprint_alias_coverage: ConnectorFootprintPeerPinCoverage
    incomplete_pin_inventory_references: tuple[Reference, ...] = ()
    repeated_function_group_count: NonNegativeCount
    repeated_function_groups_with_common_assignment_count: NonNegativeCount
    repeated_function_groups_with_different_assignments_count: NonNegativeCount
    repeated_function_groups_all_unassigned_count: NonNegativeCount
    repeated_function_groups_with_open_assignment_count: NonNegativeCount
    repeated_function_finding_count: NonNegativeCount
    peer_pin_outlier_finding_count: NonNegativeCount
    peer_pin_divergence_finding_count: NonNegativeCount
    generic_peer_pin_all_open_finding_count: NonNegativeCount = 0
    footprint_peer_pin_unanchored_all_open_finding_count: NonNegativeCount = 0

    @model_validator(mode="after")
    def consistent_connector_peer_coverage(self) -> ConnectorPeerPinHeuristicCoverage:
        if self.fitted_connector_count > self.connector_candidate_count:
            raise ValueError("Fitted connector count cannot exceed candidate connector count")
        if self.exact_symbol_peer_group_count > self.fitted_connector_count:
            raise ValueError("Exact-symbol peer groups cannot exceed fitted connector count")
        if self.exact_symbol_peer_group_count > self.fitted_connector_count // 2:
            raise ValueError("Each exact-symbol peer group requires at least two fitted connectors")
        if self.part_id_alias_coverage.netlist_sha256 != self.netlist_sha256:
            raise ValueError(
                "Connector PART_ID alias coverage must use this report's native netlist"
            )
        if self.footprint_alias_coverage.netlist_sha256 != self.netlist_sha256:
            raise ValueError(
                "Connector footprint alias coverage must use this report's native netlist"
            )
        if self.exact_symbol_pin_group_count != (
            self.exact_symbol_pin_groups_with_common_assignment_count
            + self.exact_symbol_pin_groups_with_different_assignments_count
            + self.exact_symbol_pin_groups_all_unassigned_count
        ):
            raise ValueError("Exact-symbol pin assignment states must account for every peer group")
        if self.exact_symbol_pin_groups_with_open_assignment_count > (
            self.exact_symbol_pin_groups_with_different_assignments_count
            + self.exact_symbol_pin_groups_all_unassigned_count
        ):
            raise ValueError(
                "Open exact-symbol assignments must be classified as different or empty"
            )
        if self.exact_symbol_pin_group_count != (
            self.exact_symbol_pin_groups_with_unknown_function_count
            + self.exact_symbol_pin_groups_with_meaningful_functions_count
        ):
            raise ValueError("Exact-symbol function states must account for every peer group")
        if self.repeated_function_group_count != (
            self.repeated_function_groups_with_common_assignment_count
            + self.repeated_function_groups_with_different_assignments_count
            + self.repeated_function_groups_all_unassigned_count
        ):
            raise ValueError("Repeated-function assignment states must account for every group")
        if self.repeated_function_groups_with_open_assignment_count > (
            self.repeated_function_groups_with_different_assignments_count
            + self.repeated_function_groups_all_unassigned_count
        ):
            raise ValueError(
                "Open repeated-function assignments must be classified as different or empty"
            )
        if self.repeated_function_finding_count > self.repeated_function_group_count:
            raise ValueError("Repeated-function findings cannot exceed compared groups")
        if (
            self.peer_pin_outlier_finding_count
            + self.peer_pin_divergence_finding_count
            + self.footprint_alias_coverage.open_outlier_finding_count
            + self.footprint_alias_coverage.named_signal_divergence_finding_count
            + self.footprint_alias_coverage.unanchored_named_signal_divergence_finding_count
            + self.footprint_alias_coverage.named_signal_all_open_finding_count
            + self.footprint_alias_coverage.unanchored_named_signal_all_open_finding_count
            + self.footprint_alias_coverage.named_power_input_divergence_finding_count
            + self.footprint_alias_coverage.unanchored_general_named_power_input_divergence_finding_count
            + self.footprint_alias_coverage.unanchored_named_power_input_open_finding_count
            + self.footprint_alias_coverage.unanchored_named_power_output_open_finding_count
            + self.footprint_alias_coverage.unanchored_named_signal_open_finding_count
            + self.footprint_alias_coverage.named_power_input_all_open_finding_count
            + self.footprint_alias_coverage.named_power_output_all_open_finding_count
            + self.footprint_alias_coverage.named_power_output_divergence_finding_count
            + self.footprint_alias_coverage.unanchored_named_power_output_divergence_finding_count
            + self.footprint_alias_coverage.named_passive_divergence_finding_count
            + self.footprint_alias_coverage.unanchored_named_passive_divergence_finding_count
            + self.footprint_alias_coverage.named_return_divergence_finding_count
            + self.footprint_alias_coverage.all_open_finding_count
            + self.footprint_alias_coverage.unanchored_all_open_finding_count
            > self.exact_symbol_pin_group_count
            + self.part_id_alias_coverage.compared_pin_group_count
            + self.footprint_alias_coverage.compared_pin_group_count
            + self.footprint_alias_coverage.all_open_peer_pin_group_count
            + self.footprint_alias_coverage.named_power_input_all_open_peer_pin_group_count
            + self.footprint_alias_coverage.named_power_output_all_open_peer_pin_group_count
            + self.footprint_alias_coverage.named_signal_all_open_peer_pin_group_count
            + self.footprint_alias_coverage.unanchored_open_peer_pin_group_count
        ):
            raise ValueError("Peer-pin findings cannot exceed compared connector pin groups")
        if self.generic_peer_pin_all_open_finding_count > (
            self.exact_symbol_pin_groups_all_unassigned_count
            + self.part_id_alias_coverage.all_unassigned_pin_group_count
        ):
            raise ValueError(
                "All-open generic findings cannot exceed all-unassigned exact-symbol and PART_ID groups"
            )
        if self.footprint_peer_pin_unanchored_all_open_finding_count != (
            self.footprint_alias_coverage.unanchored_all_open_finding_count
        ):
            raise ValueError("Unanchored footprint all-open counts must reconcile")
        if self.status == "NO_CONNECTOR_CANDIDATES" and self.connector_candidate_count:
            raise ValueError("No-connector coverage cannot contain connector candidates")
        if self.status == "NO_FITTED_CONNECTORS" and (
            not self.connector_candidate_count or self.fitted_connector_count
        ):
            raise ValueError("No-fitted coverage requires candidates that are all unpopulated")
        if self.status == "NO_EXACT_SYMBOL_PEERS" and self.exact_symbol_peer_group_count:
            raise ValueError("No-peer coverage cannot contain exact-symbol peer groups")
        if self.status == "NO_EXACT_SYMBOL_PEERS" and (
            not self.connector_candidate_count or not self.fitted_connector_count
        ):
            raise ValueError("No-peer coverage requires at least one fitted connector candidate")
        if self.status == "NO_COMPARABLE_PIN_GROUPS" and (
            not self.exact_symbol_peer_group_count
            or self.exact_symbol_pin_group_count
            or self.incomplete_pin_inventory_references
        ):
            raise ValueError(
                "No-comparable-pin coverage requires complete but empty peer inventories"
            )
        if self.status == "INCOMPLETE_PIN_INVENTORY" and not (
            self.incomplete_pin_inventory_references
        ):
            raise ValueError("Incomplete connector peer coverage requires missing pin inventories")
        if self.status == "EVALUATED" and not self.exact_symbol_pin_group_count:
            raise ValueError("Evaluated connector peer coverage requires comparable pin groups")
        return self

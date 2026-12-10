"""Assemble source-bound coverage for connector footprint aliases."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_footprint_named_passive_divergence import NamedPassiveDivergenceEvaluation
from .connector_footprint_named_power_input_all_open import NamedPowerInputAllOpenEvaluation
from .connector_footprint_named_power_input_divergence import NamedPowerInputDivergenceEvaluation
from .connector_footprint_named_power_output_all_open import NamedPowerOutputAllOpenEvaluation
from .connector_footprint_named_power_output_divergence import NamedPowerOutputDivergenceEvaluation
from .connector_footprint_named_signal_all_open import NamedSignalAllOpenEvaluation
from .connector_footprint_named_signal_divergence import NamedSignalDivergenceEvaluation
from .connector_footprint_passive_return_divergence import PassiveReturnDivergenceEvaluation
from .connector_footprint_passive_supply_all_open import PassiveSupplyAllOpenEvaluation
from .connector_footprint_passive_supply_divergence import PassiveSupplyDivergenceEvaluation
from .connector_footprint_peer_coverage_models import ConnectorFootprintPeerPinCoverage
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_peer_pin_candidate_results import ConnectorPeerPinFindingCounts


@dataclass(frozen=True, slots=True)
class ConnectorFootprintNamedCoverageEvaluations:
    """Typed named-pin evaluations that feed footprint-peer coverage."""

    signal_divergence: NamedSignalDivergenceEvaluation
    power_input_divergence: NamedPowerInputDivergenceEvaluation
    power_input_all_open: NamedPowerInputAllOpenEvaluation
    passive_supply_all_open: PassiveSupplyAllOpenEvaluation
    power_output_all_open: NamedPowerOutputAllOpenEvaluation
    signal_all_open: NamedSignalAllOpenEvaluation
    power_output_divergence: NamedPowerOutputDivergenceEvaluation
    passive_divergence: NamedPassiveDivergenceEvaluation
    passive_supply_divergence: PassiveSupplyDivergenceEvaluation
    passive_return_divergence: PassiveReturnDivergenceEvaluation


@dataclass(frozen=True, slots=True)
class ConnectorFootprintPeerPinCoverageInput:
    """Owned scan, candidate counts, and named evaluations for one coverage report."""

    scan: ConnectorFootprintPeerPinScan
    netlist_sha256: str
    finding_counts: ConnectorPeerPinFindingCounts
    named_evaluations: ConnectorFootprintNamedCoverageEvaluations


def build_connector_footprint_peer_pin_coverage(
    inputs: ConnectorFootprintPeerPinCoverageInput,
) -> ConnectorFootprintPeerPinCoverage:
    """Build coverage from the connector-owned scan and finding records."""
    scan = inputs.scan
    finding_counts = inputs.finding_counts
    named = inputs.named_evaluations
    netlist_sha256 = inputs.netlist_sha256
    incomplete_count = sum(
        (
            scan.incomplete_pin_inventory_group_count,
            scan.incomplete_pin_metadata_group_count,
            scan.unassigned_assignment_pin_group_count,
            scan.ambiguous_assignment_pin_group_count,
        )
    )
    status = (
        "NO_CANDIDATES"
        if scan.candidate_group_count == 0
        else "INCOMPLETE_EVIDENCE"
        if scan.eligible_peer_group_count == 0 and scan.differing_pin_metadata_group_count == 0
        else "PARTIALLY_EVALUATED"
        if scan.differing_pin_metadata_group_count > 0
        else "NO_PEER_SCOPES"
        if scan.peer_scope_group_count == 0
        else "NO_COMPARABLE_ASSIGNMENTS"
        if scan.evaluated_pin_group_count == 0
        else "NO_SHARED_ASSIGNMENT_ANCHOR"
        if (
            scan.common_anchor_group_count == 0
            and finding_counts.footprint_peer_pin_unanchored_divergence_finding_count == 0
        )
        else "PARTIALLY_EVALUATED"
        if incomplete_count > 0
        else "NO_DIVERGENT_ASSIGNMENTS"
        if (
            scan.generic_different_assignment_pin_group_count
            + named.signal_divergence.candidate_count
            + named.power_input_divergence.candidate_count
            + named.power_output_divergence.candidate_count
            + named.passive_divergence.candidate_count
            + named.passive_supply_divergence.candidate_count
            + named.passive_return_divergence.candidate_count
            + finding_counts.footprint_peer_pin_unanchored_divergence_finding_count
            == 0
        )
        else "EVALUATED"
    )
    return ConnectorFootprintPeerPinCoverage(
        status=status,
        netlist_sha256=netlist_sha256,
        candidate_group_count=scan.candidate_group_count,
        incomplete_pin_inventory_group_count=scan.incomplete_pin_inventory_group_count,
        incomplete_pin_metadata_group_count=scan.incomplete_pin_metadata_group_count,
        differing_pin_metadata_group_count=scan.differing_pin_metadata_group_count,
        eligible_peer_group_count=scan.eligible_peer_group_count,
        peer_scope_group_count=scan.peer_scope_group_count,
        evaluated_pin_group_count=scan.evaluated_pin_group_count,
        compared_pin_group_count=scan.compared_pin_group_count,
        common_assignment_pin_group_count=scan.common_assignment_pin_group_count,
        different_assignment_pin_group_count=scan.different_assignment_pin_group_count,
        unassigned_assignment_pin_group_count=scan.unassigned_assignment_pin_group_count,
        ambiguous_assignment_pin_group_count=scan.ambiguous_assignment_pin_group_count,
        generic_different_assignment_pin_group_count=(
            scan.generic_different_assignment_pin_group_count
        ),
        non_generic_different_assignment_pin_group_count=(
            scan.non_generic_different_assignment_pin_group_count
        ),
        common_anchor_group_count=scan.common_anchor_group_count,
        unanchored_different_assignment_pin_group_count=(
            scan.unanchored_different_assignment_pin_group_count
        ),
        reviewed_unanchored_divergence_finding_count=(
            finding_counts.footprint_peer_pin_unanchored_divergence_finding_count
        ),
        unreviewed_peer_assignment_scope_finding_count=(
            finding_counts.footprint_peer_unreviewed_scope_finding_count
        ),
        uncovered_peer_assignment_scope_finding_count=(
            finding_counts.footprint_peer_uncovered_scope_finding_count
        ),
        divergence_finding_count=finding_counts.footprint_peer_pin_divergence_finding_count,
        open_peer_pin_group_count=scan.open_peer_pin_group_count,
        unanchored_open_peer_pin_group_count=scan.unanchored_open_peer_pin_group_count,
        open_outlier_finding_count=(finding_counts.footprint_peer_pin_open_outlier_finding_count),
        generic_open_outlier_finding_count=(
            finding_counts.generic_footprint_peer_pin_open_outlier_finding_count
        ),
        all_open_peer_pin_group_count=scan.all_open_peer_pin_group_count,
        unanchored_all_open_peer_pin_group_count=scan.unanchored_all_open_peer_pin_group_count,
        all_open_finding_count=finding_counts.footprint_peer_pin_all_open_finding_count,
        named_signal_different_assignment_pin_group_count=(named.signal_divergence.candidate_count),
        unanchored_named_signal_divergence_pin_group_count=(
            named.signal_divergence.unanchored_count
        ),
        named_signal_divergence_finding_count=(
            finding_counts.footprint_named_signal_divergence_finding_count
        ),
        named_power_input_different_assignment_pin_group_count=(
            named.power_input_divergence.candidate_count
        ),
        unanchored_named_power_input_divergence_pin_group_count=(
            named.power_input_divergence.unanchored_count
        ),
        named_power_input_divergence_finding_count=(
            finding_counts.footprint_named_power_input_divergence_finding_count
        ),
        named_power_input_all_open_peer_pin_group_count=(
            named.power_input_all_open.candidate_count
        ),
        unanchored_named_power_input_all_open_peer_pin_group_count=(
            named.power_input_all_open.unanchored_count
        ),
        named_power_input_all_open_finding_count=(
            finding_counts.footprint_named_power_input_all_open_finding_count
        ),
        passive_supply_all_open_peer_pin_group_count=(
            named.passive_supply_all_open.candidate_count
        ),
        unanchored_passive_supply_all_open_peer_pin_group_count=(
            named.passive_supply_all_open.unanchored_count
        ),
        passive_supply_all_open_finding_count=(
            finding_counts.footprint_passive_supply_all_open_finding_count
        ),
        named_power_output_all_open_peer_pin_group_count=(
            named.power_output_all_open.candidate_count
        ),
        unanchored_named_power_output_all_open_peer_pin_group_count=(
            named.power_output_all_open.unanchored_count
        ),
        named_power_output_all_open_finding_count=(
            finding_counts.footprint_named_power_output_all_open_finding_count
        ),
        named_signal_all_open_peer_pin_group_count=named.signal_all_open.candidate_count,
        unanchored_named_signal_all_open_peer_pin_group_count=(
            named.signal_all_open.unanchored_count
        ),
        named_signal_all_open_finding_count=(
            finding_counts.footprint_named_signal_all_open_finding_count
        ),
        named_power_output_different_assignment_pin_group_count=(
            named.power_output_divergence.candidate_count
        ),
        unanchored_named_power_output_divergence_pin_group_count=(
            named.power_output_divergence.unanchored_count
        ),
        named_power_output_divergence_finding_count=(
            finding_counts.footprint_named_power_output_divergence_finding_count
        ),
        named_passive_different_assignment_pin_group_count=(
            named.passive_divergence.candidate_count
            + named.passive_supply_divergence.candidate_count
        ),
        unanchored_named_passive_divergence_pin_group_count=(
            named.passive_divergence.unanchored_count
            + named.passive_supply_divergence.unanchored_count
        ),
        named_passive_divergence_finding_count=(
            finding_counts.footprint_named_passive_divergence_finding_count
            + finding_counts.footprint_passive_supply_divergence_finding_count
        ),
        passive_return_different_assignment_pin_group_count=(
            named.passive_return_divergence.candidate_count
        ),
        unanchored_passive_return_divergence_pin_group_count=(
            named.passive_return_divergence.unanchored_count
        ),
        passive_return_divergence_finding_count=(
            finding_counts.footprint_passive_return_divergence_finding_count
        ),
        footprint_peer_pin_candidate_sources=finding_counts.footprint_peer_pin_candidate_sources,
        footprint_named_open_outlier_candidate_sources=(
            finding_counts.footprint_named_open_outlier_candidate_sources
        ),
    )

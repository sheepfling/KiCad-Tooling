"""Adapt bounded footprint-alias pin scans to review-only lint candidates."""

from __future__ import annotations

from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_coverage_models import ConnectorCoverageReport
from .connector_footprint_named_passive_divergence import (
    evaluate_footprint_named_passive_assignment_divergence,
)
from .connector_footprint_named_passive_open import (
    footprint_named_passive_open_outlier_candidates,
)
from .connector_footprint_named_power_input_all_open import (
    evaluate_footprint_named_power_input_all_open,
)
from .connector_footprint_named_power_input_divergence import (
    evaluate_footprint_named_power_input_assignment_divergence,
)
from .connector_footprint_named_power_output_all_open import (
    evaluate_footprint_named_power_output_all_open,
)
from .connector_footprint_named_power_output_divergence import (
    evaluate_footprint_named_power_output_assignment_divergence,
)
from .connector_footprint_named_signal_all_open import (
    evaluate_footprint_named_signal_all_open,
)
from .connector_footprint_named_signal_divergence import (
    evaluate_footprint_named_signal_assignment_divergence,
)
from .connector_footprint_named_signal_mode_dependent_open import (
    footprint_named_signal_mode_dependent_open_outlier_candidates,
)
from .connector_footprint_passive_return_divergence import (
    evaluate_footprint_passive_return_assignment_divergence,
)
from .connector_footprint_passive_supply_all_open import (
    evaluate_footprint_passive_supply_all_open,
)
from .connector_footprint_passive_supply_divergence import (
    evaluate_footprint_passive_supply_assignment_divergence,
)
from .connector_footprint_passive_supply_open import (
    footprint_passive_supply_open_outlier_candidates,
)
from .connector_footprint_peer_metadata import (
    connector_footprint_peer_pin_metadata_assignment_divergences,
)
from .connector_footprint_peer_metadata_open import (
    connector_footprint_peer_pin_metadata_open_outliers,
)
from .connector_footprint_peer_missing_metadata import (
    connector_footprint_peer_pin_missing_metadata_assignment_divergences,
)
from .connector_footprint_peer_missing_metadata_all_open import (
    connector_footprint_peer_pin_missing_metadata_all_open,
)
from .connector_footprint_peer_missing_metadata_open import (
    connector_footprint_peer_pin_missing_metadata_open_outliers,
)
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_footprint_peer_pins import (
    scan_connector_footprint_peer_pin_assignments,
)
from .connector_footprint_peer_unanchored_coverage_review import (
    uncovered_unanchored_connector_alias_scope,
)
from .connector_footprint_peer_unanchored_divergence import (
    reviewed_unanchored_connector_alias_divergences,
)
from .connector_footprint_peer_unanchored_scope_review import (
    unreviewed_unanchored_connector_alias_scope,
)
from .connector_footprint_power_input import footprint_named_power_input_open_outlier_candidates
from .connector_footprint_power_output import (
    footprint_named_power_output_open_outlier_candidates,
)
from .connector_footprint_same_voltage_power_input import (
    unanchored_same_voltage_power_input_candidates,
)
from .connector_footprint_signal_input import (
    footprint_named_signal_input_open_outlier_candidates,
)
from .connector_footprint_signal_output import (
    footprint_named_signal_output_open_outlier_candidates,
)
from .connector_identity import pin_function_is_generic
from .design_lint_connector_footprint_candidate_evidence import (
    connector_footprint_peer_pin_candidate,
)
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


def connector_footprint_peer_pin_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
    connector_coverage: ConnectorCoverageReport | None = None,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[Candidate, ...]:
    """Create review prompts when footprint-similar connector pin assignments differ."""
    scan = scan_connector_footprint_peer_pin_assignments(
        observed,
        declared_references,
        peer_assignment_groups,
        netlist_sha256=netlist_sha256,
    )
    metadata_divergences = connector_footprint_peer_pin_metadata_assignment_divergences(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    missing_metadata_divergences = (
        connector_footprint_peer_pin_missing_metadata_assignment_divergences(
            observed,
            declared_references,
            peer_assignment_groups,
        )
    )
    missing_metadata_open_outliers = connector_footprint_peer_pin_missing_metadata_open_outliers(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    missing_metadata_all_open = connector_footprint_peer_pin_missing_metadata_all_open(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    metadata_open_outliers = connector_footprint_peer_pin_metadata_open_outliers(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    divergence_candidates = tuple(
        connector_footprint_peer_pin_candidate(item) for item in scan.divergences
    )
    named_signal_divergence = evaluate_footprint_named_signal_assignment_divergence(scan)
    named_power_input_divergence = evaluate_footprint_named_power_input_assignment_divergence(scan)
    named_power_input_all_open = evaluate_footprint_named_power_input_all_open(scan)
    named_power_output_all_open = evaluate_footprint_named_power_output_all_open(scan)
    named_signal_all_open = evaluate_footprint_named_signal_all_open(scan)
    named_power_output_divergence = evaluate_footprint_named_power_output_assignment_divergence(
        scan
    )
    named_passive_divergence = evaluate_footprint_named_passive_assignment_divergence(scan)
    passive_supply_divergence = evaluate_footprint_passive_supply_assignment_divergence(scan)
    passive_return_divergence = evaluate_footprint_passive_return_assignment_divergence(scan)
    passive_supply_all_open = evaluate_footprint_passive_supply_all_open(scan)
    return (
        *metadata_divergences,
        *missing_metadata_divergences,
        *missing_metadata_open_outliers,
        *missing_metadata_all_open,
        *metadata_open_outliers,
        *divergence_candidates,
        *reviewed_unanchored_connector_alias_divergences(scan, connector_coverage),
        *unreviewed_unanchored_connector_alias_scope(scan, observed, connector_coverage),
        *uncovered_unanchored_connector_alias_scope(scan, connector_coverage),
        *named_signal_divergence.candidates,
        *named_power_input_divergence.candidates,
        *unanchored_same_voltage_power_input_candidates(scan),
        *named_power_input_all_open.candidates,
        *named_power_output_all_open.candidates,
        *named_signal_all_open.candidates,
        *named_power_output_divergence.candidates,
        *named_passive_divergence.candidates,
        *passive_supply_divergence.candidates,
        *passive_return_divergence.candidates,
        *passive_supply_all_open.candidates,
        *footprint_passive_supply_open_outlier_candidates(scan, connector_coverage),
        *_footprint_peer_pin_open_candidates(scan),
        *footprint_named_power_input_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_signal_input_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_power_output_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_signal_output_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_signal_mode_dependent_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_passive_open_outlier_candidates(scan, connector_coverage),
        *_footprint_peer_pin_all_open_candidates(scan),
    )


def _footprint_peer_pin_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Review generic pin contacts left open on a subset of footprint peers."""
    return tuple(
        connector_footprint_peer_pin_candidate(item)
        for item in scan.open_outliers
        if pin_function_is_generic(item.pin_function)
    )


def _footprint_peer_pin_all_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Create opt-in review prompts for generic contacts open on every alias peer."""
    return tuple(
        connector_footprint_peer_pin_candidate(item)
        for item in scan.all_open
    )

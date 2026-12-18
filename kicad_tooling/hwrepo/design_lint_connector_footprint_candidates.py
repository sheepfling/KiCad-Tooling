"""Adapt bounded footprint-alias pin scans to review-only lint candidates."""

from __future__ import annotations

from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_coverage_models import ConnectorCoverageReport
from .connector_footprint_distinct_voltage_power_input import (
    unanchored_distinct_voltage_power_input_candidates,
)
from .connector_footprint_named_passive_divergence import (
    evaluate_footprint_named_passive_assignment_divergence,
)
from .connector_footprint_named_passive_open import (
    footprint_named_passive_open_outlier_candidates,
)
from .connector_footprint_named_passive_unanchored_divergence import (
    evaluate_unanchored_named_passive_assignment_divergence,
)
from .connector_footprint_named_power_input_all_open import (
    evaluate_footprint_named_power_input_all_open,
)
from .connector_footprint_named_power_input_divergence import (
    evaluate_footprint_named_power_input_assignment_divergence,
    unanchored_general_power_input_divergence_candidates,
)
from .connector_footprint_named_power_input_unanchored_open import (
    unanchored_named_power_input_open_candidates,
)
from .connector_footprint_named_power_output_all_open import (
    evaluate_footprint_named_power_output_all_open,
)
from .connector_footprint_named_power_output_divergence import (
    evaluate_footprint_named_power_output_assignment_divergence,
    evaluate_unanchored_footprint_named_power_output_assignment_divergence,
)
from .connector_footprint_named_power_output_unanchored_open import (
    unanchored_named_power_output_open_candidates,
)
from .connector_footprint_named_return_all_open import (
    named_return_all_open_candidates,
    unanchored_named_return_all_open_candidates,
)
from .connector_footprint_named_return_divergence import (
    evaluate_footprint_named_return_assignment_divergence,
)
from .connector_footprint_named_return_open import footprint_named_return_open_outlier_candidates
from .connector_footprint_named_return_unanchored_open import (
    unanchored_named_return_open_candidates,
)
from .connector_footprint_named_signal_all_open import (
    evaluate_footprint_named_signal_all_open,
)
from .connector_footprint_named_signal_all_open_unanchored import (
    unanchored_named_signal_all_open_candidates,
)
from .connector_footprint_named_signal_divergence import (
    evaluate_footprint_named_signal_assignment_divergence,
)
from .connector_footprint_named_signal_mode_dependent_open import (
    footprint_named_signal_mode_dependent_open_outlier_candidates,
)
from .connector_footprint_named_signal_unanchored_divergence import (
    evaluate_unanchored_named_signal_assignment_divergence,
)
from .connector_footprint_named_signal_unanchored_open import (
    unanchored_named_signal_open_candidates,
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
from .connector_footprint_peer_missing_metadata_open import (
    connector_footprint_peer_pin_missing_metadata_open_outliers,
)
from .connector_footprint_peer_pin_function_metadata import (
    connector_footprint_peer_pin_function_metadata_gaps,
)
from .connector_footprint_peer_pin_inventory_variance import (
    connector_footprint_peer_pin_inventory_variances,
)
from .connector_footprint_peer_pin_metadata_open_part_id import (
    connector_footprint_peer_pin_metadata_open_part_id_outliers,
    connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers,
)
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScan
from .connector_footprint_peer_pins import (
    scan_connector_footprint_peer_pin_assignments,
)
from .connector_footprint_peer_unanchored_all_open import (
    unanchored_footprint_peer_pin_all_open_candidates,
)
from .connector_footprint_peer_unanchored_coverage_review import (
    uncovered_unanchored_connector_alias_scope,
)
from .connector_footprint_peer_unanchored_divergence import (
    reviewed_unanchored_connector_alias_divergences,
)
from .connector_footprint_peer_unanchored_open_outlier import (
    unanchored_footprint_peer_pin_open_outlier_candidates,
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
    ConnectorFootprintPeerPinCandidate,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


def connector_footprint_peer_pin_candidates(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
    connector_coverage: ConnectorCoverageReport | None = None,
) -> tuple[Candidate, ...]:
    """Create review prompts when footprint-similar connector pin assignments differ."""
    scan = scan_connector_footprint_peer_pin_assignments(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    function_metadata_gaps = connector_footprint_peer_pin_function_metadata_gaps(
        observed,
        declared_references,
    )
    pin_inventory_variances = connector_footprint_peer_pin_inventory_variances(
        observed,
        declared_references,
    )
    metadata_open_part_id_outliers = connector_footprint_peer_pin_metadata_open_part_id_outliers(
        observed,
        declared_references,
    )
    metadata_open_part_id_without_anchor_outliers = (
        connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers(
            observed,
            declared_references,
        )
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
    metadata_open_outliers = connector_footprint_peer_pin_metadata_open_outliers(
        observed,
        declared_references,
        peer_assignment_groups,
    )
    divergence_candidates = tuple(
        ConnectorFootprintPeerPinCandidate.from_scan(
            scan,
            item,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number}",
            message=(
                "Fitted connector instances with distinct native symbols share the same value, "
                "footprint, complete pin inventory, and matching pin-function and electrical-type "
                "metadata. Their generic contacts use different assigned nets while another "
                "contact shares a net. Review the approved pinout and intended port isolation; "
                "these similarity clues do not prove the contacts should be common."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in scan.divergences
    )
    named_signal_divergence = evaluate_footprint_named_signal_assignment_divergence(scan)
    unanchored_named_signal_divergence = evaluate_unanchored_named_signal_assignment_divergence(
        scan
    )
    named_power_input_divergence = evaluate_footprint_named_power_input_assignment_divergence(scan)
    named_power_input_all_open = evaluate_footprint_named_power_input_all_open(scan)
    named_power_output_all_open = evaluate_footprint_named_power_output_all_open(scan)
    named_signal_all_open = evaluate_footprint_named_signal_all_open(scan)
    named_power_output_divergence = evaluate_footprint_named_power_output_assignment_divergence(
        scan
    )
    named_passive_divergence = evaluate_footprint_named_passive_assignment_divergence(scan)
    unanchored_named_passive_divergence = evaluate_unanchored_named_passive_assignment_divergence(
        scan
    )
    named_return_divergence = evaluate_footprint_named_return_assignment_divergence(scan)
    return (
        *metadata_divergences,
        *function_metadata_gaps,
        *pin_inventory_variances,
        *metadata_open_part_id_outliers,
        *metadata_open_part_id_without_anchor_outliers,
        *missing_metadata_divergences,
        *missing_metadata_open_outliers,
        *metadata_open_outliers,
        *divergence_candidates,
        *reviewed_unanchored_connector_alias_divergences(scan, connector_coverage),
        *unreviewed_unanchored_connector_alias_scope(scan, observed, connector_coverage),
        *uncovered_unanchored_connector_alias_scope(scan, connector_coverage),
        *named_signal_divergence.candidates,
        *unanchored_named_signal_divergence,
        *named_power_input_divergence.candidates,
        *unanchored_general_power_input_divergence_candidates(scan),
        *unanchored_distinct_voltage_power_input_candidates(scan),
        *unanchored_same_voltage_power_input_candidates(scan),
        *named_power_input_all_open.candidates,
        *named_power_output_all_open.candidates,
        *named_signal_all_open.candidates,
        *unanchored_named_signal_all_open_candidates(scan),
        *named_power_output_divergence.candidates,
        *evaluate_unanchored_footprint_named_power_output_assignment_divergence(scan),
        *named_passive_divergence.candidates,
        *unanchored_named_passive_divergence,
        *named_return_divergence.candidates,
        *_footprint_peer_pin_open_candidates(scan),
        *unanchored_footprint_peer_pin_open_outlier_candidates(scan),
        *footprint_named_power_input_open_outlier_candidates(scan, connector_coverage),
        *unanchored_named_power_input_open_candidates(scan, connector_coverage),
        *unanchored_named_power_output_open_candidates(scan, connector_coverage),
        *unanchored_named_signal_open_candidates(scan, connector_coverage),
        *footprint_named_signal_input_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_power_output_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_signal_output_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_signal_mode_dependent_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_passive_open_outlier_candidates(scan, connector_coverage),
        *footprint_named_return_open_outlier_candidates(scan, connector_coverage),
        *named_return_all_open_candidates(scan),
        *unanchored_named_return_all_open_candidates(scan),
        *unanchored_named_return_open_candidates(scan, connector_coverage),
        *_footprint_peer_pin_all_open_candidates(scan),
        *unanchored_footprint_peer_pin_all_open_candidates(scan),
    )


def _footprint_peer_pin_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Review generic pin contacts left open on a subset of footprint peers."""
    return tuple(
        ConnectorFootprintPeerPinCandidate.from_scan(
            scan,
            item,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number}",
            message=(
                "Fitted connector instances with distinct native symbols share the same value, "
                "footprint, complete pin inventory, and matching pin-function and electrical-type "
                "metadata. This generic contact is assigned on some peers and unassigned on others, "
                "while a separate contact has one common assigned net. Review the approved pinout "
                "for an intentional open or a missing connection; similarity does not prove that "
                "this contact must connect."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in scan.open_outliers
        if pin_function_is_generic(item.pin_function)
    )


def _footprint_peer_pin_all_open_candidates(
    scan: ConnectorFootprintPeerPinScan,
) -> tuple[Candidate, ...]:
    """Create opt-in review prompts for generic contacts open on every alias peer."""
    return tuple(
        ConnectorFootprintPeerPinCandidate.from_source_evidence(
            item,
            subject=f"{item.value} [{item.footprint}] pin {item.pin_number}",
            message=(
                "Fitted connector instances with distinct native symbols share the same value, "
                "footprint, complete pin inventory, and matching pin-function and electrical-type "
                "metadata. This generic contact is unassigned on every compared peer, while a "
                "separate contact has one common assigned net. Review the approved pinout for an "
                "intentionally unused contact or a missing connection; these similarity clues do "
                "not establish that the contact must connect."
                + (
                    " The comparison is scoped to a source-reviewed peer-assignment group."
                    if item.peer_assignment_group is not None
                    else ""
                )
            ),
        )
        for item in scan.all_open
    )

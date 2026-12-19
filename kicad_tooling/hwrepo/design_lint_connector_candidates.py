"""Coordinate connector pin and return-domain lint candidates."""

from __future__ import annotations

from .connector_board_side_contacts import connector_board_side_candidates
from .connector_board_side_signal import connector_signal_board_side_candidates
from .connector_coverage import source_matched_connector_peer_assignment_groups
from .connector_coverage_models import ConnectorCoverageReport
from .connector_mapped_return_domains_shared import shared_return_domain_candidates
from .connector_scope_coverage_candidates import connector_scope_singleton_candidates
from .connector_stateful_contact_models import ConnectorStatefulContactMap
from .connector_stateful_contacts import stateful_connector_contact_findings
from .design_lint_connector_footprint_candidates import (
    connector_footprint_peer_pin_candidates,
)
from .design_lint_connector_native_reviews import connector_native_reviews
from .design_lint_connector_peer_open_suppressions import (
    suppress_peer_named_power_input_duplicates,
)
from .design_lint_connector_pin_candidates import connector_pin_candidates
from .design_lint_connector_scan import scan_connector_candidates
from .design_lint_connectors_supply_domains import (
    mapped_supply_domains_shared_net_candidates,
)
from .design_lint_return_domain_candidates import return_domain_candidates
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

__all__ = ["connector_candidates", "scan_connector_candidates"]


def connector_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
    power_output_review_enabled: bool = True,
    stateful_contact_map: ConnectorStatefulContactMap | None = None,
    cross_voltage_enabled: bool = False,
    native_power_return_enabled: bool = False,
) -> tuple[Candidate, ...]:
    """Collect connector pin findings followed by return-domain review prompts."""
    pin_candidates = connector_pin_candidates(
        observed,
        connector_coverage=connector_coverage,
        reviewed_connector_references=reviewed_connector_references,
        power_output_review_enabled=power_output_review_enabled,
    )
    footprint_candidates = connector_footprint_peer_pin_candidates(
        observed,
        reviewed_connector_references,
        source_matched_connector_peer_assignment_groups(observed, connector_coverage),
        connector_coverage,
    )
    pin_candidates = suppress_peer_named_power_input_duplicates(
        pin_candidates,
        footprint_candidates,
    )
    return (
        *pin_candidates,
        *connector_native_reviews(
            observed,
            reviewed_connector_references,
            cross_voltage=cross_voltage_enabled,
            power_return=native_power_return_enabled,
        ),
        *connector_signal_board_side_candidates(observed, connector_coverage),
        *connector_board_side_candidates(observed, connector_coverage),
        *mapped_supply_domains_shared_net_candidates(observed, connector_coverage),
        *shared_return_domain_candidates(observed, connector_coverage),
        *connector_scope_singleton_candidates(observed, connector_coverage),
        *footprint_candidates,
        *return_domain_candidates(
            observed,
            connector_coverage=connector_coverage,
            reviewed_connector_references=reviewed_connector_references,
        ),
        *stateful_connector_contact_findings(observed, stateful_contact_map),
    )

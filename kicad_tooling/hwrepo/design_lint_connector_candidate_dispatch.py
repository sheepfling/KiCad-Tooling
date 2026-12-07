"""Coordinate connector pin and return-domain lint candidates."""

from .connector_coverage import source_matched_connector_peer_assignment_groups
from .connector_coverage_models import ConnectorCoverageReport
from .connector_mapped_return_shield_sharing import mapped_return_shield_sharing_net_candidates
from .connector_mapped_supply_return_sharing import mapped_supply_return_sharing_net_candidates
from .connector_mapped_supply_shield_sharing import mapped_supply_shield_sharing_net_candidates
from .connector_mapped_supply_signal_sharing import mapped_supply_signal_sharing_net_candidates
from .connector_peer_pin_candidate_results import (
    ConnectorCandidateResult,
    ConnectorPeerPinFindingCounts,
)
from .connector_return_spi_review import spi_connector_missing_return_candidates
from .connector_reviewed_peer_distinct_signals import (
    reviewed_peer_distinct_signals_sharing_net,
)
from .connector_reviewed_peer_power_input_split import (
    reviewed_peer_passive_power_input_open_candidates,
    reviewed_peer_power_input_split_candidates,
)
from .connector_reviewed_peer_power_output_open import reviewed_peer_power_output_open_candidates
from .connector_reviewed_peer_power_output_split import reviewed_peer_power_output_split_candidates
from .connector_reviewed_peer_signal_domains import (
    reviewed_peer_signal_domains_sharing_net,
)
from .connector_reviewed_peer_signal_split import reviewed_peer_signal_assignment_splits
from .connector_scope_coverage_candidates import connector_scope_singleton_candidates
from .connector_stateful_contact_models import ConnectorStatefulContactMap
from .connector_stateful_contacts import stateful_connector_contact_findings
from .design_lint_connector_footprint_candidates import (
    connector_footprint_peer_pin_candidates,
)
from .design_lint_connector_pin_candidates import connector_pin_candidates
from .design_lint_connectors_named_peer_return_splits import (
    mapped_named_peer_return_split_net_candidates,
)
from .design_lint_connectors_named_peer_signal_splits import (
    mapped_named_peer_signal_split_net_candidates,
)
from .design_lint_connectors_named_peer_supply_splits import (
    mapped_named_peer_supply_split_net_candidates,
)
from .design_lint_connectors_return_domains import (
    mapped_same_domain_return_split_net_candidates,
)
from .design_lint_connectors_return_domains_shared_net import (
    mapped_return_domains_shared_net_candidates,
)
from .design_lint_connectors_supply_domains import (
    mapped_same_domain_supply_split_net_candidates,
    mapped_supply_domains_shared_net_candidates,
)
from .design_lint_connectors_unreviewed_active_contact import (
    unreviewed_active_contact_candidates,
)
from .design_lint_connectors_unreviewed_open_active_contact import (
    unreviewed_open_active_contact_candidates,
)
from .design_lint_connectors_unreviewed_open_passive_contact import (
    unreviewed_open_passive_contact_candidates,
)
from .design_lint_connectors_unreviewed_open_untyped_contact import (
    unreviewed_open_untyped_contact_candidates,
)
from .design_lint_connectors_unreviewed_passive_contact import (
    unreviewed_passive_contact_candidates,
)
from .design_lint_connectors_unreviewed_passive_return import (
    unreviewed_passive_return_candidates,
)
from .design_lint_connectors_unreviewed_passive_supply import (
    unreviewed_passive_supply_candidates,
)
from .design_lint_connectors_unreviewed_power_input import (
    unreviewed_connected_power_input_candidates,
)
from .design_lint_connectors_unreviewed_power_output import (
    unreviewed_connected_power_output_candidates,
)
from .design_lint_return_domain_candidates import return_domain_candidates
from .design_lint_return_path_coverage_models import PcbReturnPathCoverageConfiguration
from .design_lint_returns_pcb_contract import connector_return_path_configuration_candidates
from .design_lint_types import Candidate
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


def connector_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
    power_output_review_enabled: bool = True,
    stateful_contact_map: ConnectorStatefulContactMap | None = None,
    pcb_return_path_coverage_configuration: PcbReturnPathCoverageConfiguration | None = None,
    netlist_sha256: Digest | None = None,
) -> tuple[Candidate, ...]:
    """Collect connector pin, return-domain, and mapped SPI return candidates."""
    return (
        *connector_pin_candidates(
            observed,
            connector_coverage=connector_coverage,
            reviewed_connector_references=reviewed_connector_references,
            power_output_review_enabled=power_output_review_enabled,
        ),
        *unreviewed_connected_power_input_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_connected_power_output_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_passive_supply_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_passive_return_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_passive_contact_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_active_contact_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_open_active_contact_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_open_passive_contact_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *unreviewed_open_untyped_contact_candidates(
            observed,
            connector_coverage,
            netlist_sha256,
        ),
        *mapped_supply_domains_shared_net_candidates(observed, connector_coverage),
        *mapped_return_domains_shared_net_candidates(observed, connector_coverage),
        *mapped_same_domain_supply_split_net_candidates(observed, connector_coverage),
        *mapped_same_domain_return_split_net_candidates(observed, connector_coverage),
        *mapped_named_peer_return_split_net_candidates(observed, connector_coverage),
        *mapped_named_peer_supply_split_net_candidates(observed, connector_coverage),
        *mapped_supply_return_sharing_net_candidates(observed, connector_coverage),
        *mapped_supply_shield_sharing_net_candidates(observed, connector_coverage),
        *mapped_return_shield_sharing_net_candidates(observed, connector_coverage),
        *mapped_supply_signal_sharing_net_candidates(observed, connector_coverage),
        *reviewed_peer_signal_assignment_splits(observed, connector_coverage),
        *mapped_named_peer_signal_split_net_candidates(observed, connector_coverage),
        *reviewed_peer_signal_domains_sharing_net(observed, connector_coverage),
        *reviewed_peer_distinct_signals_sharing_net(observed, connector_coverage),
        *reviewed_peer_power_input_split_candidates(observed, connector_coverage),
        *reviewed_peer_power_output_split_candidates(observed, connector_coverage),
        *reviewed_peer_power_output_open_candidates(observed, connector_coverage),
        *reviewed_peer_passive_power_input_open_candidates(observed, connector_coverage),
        *connector_scope_singleton_candidates(observed, connector_coverage),
        *connector_footprint_peer_pin_candidates(
            observed,
            reviewed_connector_references,
            source_matched_connector_peer_assignment_groups(observed, connector_coverage),
            connector_coverage,
        ),
        *return_domain_candidates(
            observed,
            connector_coverage=connector_coverage,
            reviewed_connector_references=reviewed_connector_references,
        ),
        *connector_return_path_configuration_candidates(
            observed,
            pcb_return_path_coverage_configuration,
            connector_coverage,
        ),
        *spi_connector_missing_return_candidates(
            observed,
            connector_coverage,
            reviewed_connector_references,
        ),
        *stateful_connector_contact_findings(observed, stateful_contact_map),
    )


def scan_connector_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
    power_output_review_enabled: bool = True,
    stateful_contact_map: ConnectorStatefulContactMap | None = None,
    pcb_return_path_coverage_configuration: PcbReturnPathCoverageConfiguration | None = None,
    netlist_sha256: Digest | None = None,
) -> ConnectorCandidateResult:
    """Return connector findings with the summary needed by peer-pin coverage."""
    found = connector_candidates(
        observed,
        connector_coverage=connector_coverage,
        reviewed_connector_references=reviewed_connector_references,
        power_output_review_enabled=power_output_review_enabled,
        stateful_contact_map=stateful_contact_map,
        pcb_return_path_coverage_configuration=pcb_return_path_coverage_configuration,
        netlist_sha256=netlist_sha256,
    )
    return ConnectorCandidateResult(found, ConnectorPeerPinFindingCounts.from_candidates(found))

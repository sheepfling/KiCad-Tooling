"""Translate source-bound connector pin and peer-assignment observations."""

from __future__ import annotations

from .connector_coverage import (
    source_matched_connector_peer_assignment_groups,
    source_matched_connector_pin_evidence,
    source_matched_connector_return_comparison_groups,
    source_matched_connector_supply_comparison_groups,
)
from .connector_coverage_models import ConnectorCoverageReport
from .connector_mapped_cross_return_domains import mapped_cross_return_domain_candidates
from .connector_mapped_cross_supply_domains import mapped_cross_supply_domain_candidates
from .connector_mapped_interface_pins import (
    mapped_other_contacts_on_named_rails,
    mapped_shield_contacts_on_return_nets,
    mapped_shield_contacts_on_supply_rails,
    mapped_signal_contacts_on_named_rails,
    mapped_supply_contacts_on_return_nets,
    unassigned_mapped_interface_other_pins,
    unassigned_mapped_interface_power_contacts,
    unassigned_mapped_interface_shield_pins,
    unassigned_mapped_interface_signal_pins,
)
from .connector_mapped_power_return_sharing import mapped_power_contact_sharing_candidates
from .connector_mapped_return_split_nets import mapped_return_contacts_split_nets
from .connector_mapped_shield_signal_sharing import (
    mapped_shields_sharing_signal_nets,
    mapped_signals_sharing_return_nets,
    mapped_signals_sharing_supply_nets,
)
from .connector_mapped_signal_sharing import mapped_distinct_signal_contacts_sharing_net
from .connector_mapped_signal_split_nets import mapped_repeated_signal_contacts_split_nets
from .connector_mapped_supply_split_nets import mapped_supply_contacts_split_nets
from .connector_peer_candidate_evidence import (
    ConnectorPeerPinAssignmentCandidate,
    ConnectorPeerPinAssignmentFindingEvidence,
    ConnectorPeerPinAssignmentScanEvidence,
    RepeatedConnectorPinCandidate,
    RepeatedConnectorPinFindingEvidence,
    RepeatedConnectorPinScanEvidence,
    connector_group_message,
)
from .connector_peer_generic_power_input_all_open import (
    connector_generic_power_input_all_open_candidates,
)
from .connector_peer_generic_power_input_all_open_unanchored import (
    connector_generic_power_input_all_open_unanchored_candidates,
)
from .connector_peer_generic_power_input_open_outlier import (
    connector_generic_power_input_open_outlier_candidates,
)
from .connector_peer_generic_power_input_open_outlier_unanchored import (
    connector_generic_power_input_open_outlier_unanchored_candidates,
)
from .connector_peer_generic_power_output_all_open import (
    connector_generic_power_output_all_open_candidates,
)
from .connector_peer_generic_power_output_all_open_unanchored import (
    connector_generic_power_output_all_open_unanchored_candidates,
)
from .connector_peer_generic_power_output_open_outlier import (
    connector_generic_power_output_open_outlier_candidates,
)
from .connector_peer_generic_power_output_open_outlier_unanchored import (
    connector_generic_power_output_open_outlier_unanchored_candidates,
)
from .connector_peer_pin_all_open import all_open_generic_connector_peer_pin_candidates
from .connector_peer_pin_all_open_unanchored import (
    unanchored_all_open_generic_connector_peer_pin_candidates,
)
from .connector_peer_power_input import (
    connector_named_power_input_all_open,
    connector_named_power_input_assignment_divergence,
    connector_named_power_input_open_assignments,
)
from .connector_peer_power_output import (
    connector_named_power_output_all_open,
    connector_named_power_output_assignment_divergence,
    connector_named_power_output_open_assignments,
)
from .connector_return_pins import (
    unconnected_generic_power_input_connector_pins,
    unconnected_generic_power_output_connector_pins,
    unconnected_named_connector_pins,
)
from .connector_unconnected_named_power_input import (
    unconnected_named_power_input_candidates,
)
from .design_lint_connector_unconnected_pin_candidate_evidence import (
    UnconnectedConnectorPinCandidate,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


def connector_pin_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
    power_output_review_enabled: bool = True,
) -> tuple[Candidate, ...]:
    """Build review prompts from connector pin roles and peer assignments."""
    found: list[Candidate] = []
    reviewed_connector_pins = source_matched_connector_pin_evidence(
        observed,
        connector_coverage,
    )

    reviewed_connector_peer_assignment_groups = source_matched_connector_peer_assignment_groups(
        observed,
        connector_coverage,
    )
    reviewed_connector_return_comparison_groups = source_matched_connector_return_comparison_groups(
        observed, connector_coverage
    )
    reviewed_connector_supply_comparison_groups = source_matched_connector_supply_comparison_groups(
        observed, connector_coverage
    )

    unconnected_named_pins = unconnected_named_connector_pins(
        observed,
        reviewed_connector_references,
        reviewed_connector_pins,
    )

    named_open_connector_pins = frozenset(item.pin for item in unconnected_named_pins) | frozenset(
        pin
        for pin, mapped in reviewed_connector_pins.items()
        if mapped.unconnected_reason is not None
    )

    unconnected_power_input_pins = unconnected_generic_power_input_connector_pins(
        observed,
        reviewed_connector_references,
        excluded_pins=named_open_connector_pins,
    )

    unconnected_power_input_pin_keys = frozenset(
        item.pin.casefold() for item in unconnected_power_input_pins
    )

    for pin in unconnected_power_input_pins:
        found.append(
            UnconnectedConnectorPinCandidate.from_source_evidence(
                pin,
                observed=observed,
                declared_connectors=reviewed_connector_references,
                excluded_pins=named_open_connector_pins,
                subject=f"{pin.pin}: generic native power-input pin is unassigned",
                message=(
                    "KiCad's native symbol metadata classifies this generic connector pin as "
                    "power_in, but the exported netlist assigns it to no net. Review the approved "
                    "pinout to determine whether the contact is intentionally open or whether a "
                    "power or reference connection is missing. The electrical type does not "
                    "identify the contact's specific role or require it to be connected."
                ),
            )
        )

    mapped_connector_references = tuple(
        pin.rsplit(".", maxsplit=1)[0] for pin in reviewed_connector_pins
    )
    named_power_input_candidates = unconnected_named_power_input_candidates(
        observed,
        tuple(sorted(set(reviewed_connector_references) | set(mapped_connector_references))),
        excluded_pins=frozenset(named_open_connector_pins),
    )
    found.extend(named_power_input_candidates)
    unconnected_power_input_pin_keys = unconnected_power_input_pin_keys | frozenset(
        candidate.source_evidence.pin.pin.casefold() for candidate in named_power_input_candidates
    )

    unconnected_power_output_pins = unconnected_generic_power_output_connector_pins(
        observed,
        reviewed_connector_references,
        excluded_pins=named_open_connector_pins,
    )
    unconnected_power_output_pin_keys = frozenset(
        item.pin.casefold() for item in unconnected_power_output_pins
    )
    for pin in unconnected_power_output_pins:
        found.append(
            UnconnectedConnectorPinCandidate.from_source_evidence(
                pin,
                observed=observed,
                declared_connectors=reviewed_connector_references,
                excluded_pins=named_open_connector_pins,
                subject=f"{pin.pin}: generic native power-output pin is unassigned",
                message=(
                    "KiCad's native symbol metadata classifies this generic connector pin as "
                    "power_out, but the exported netlist assigns it to no net. Review the "
                    "approved pinout to determine whether the contact is intentionally open "
                    "or whether a power-output connection is missing. The electrical type does "
                    "not identify the contact's specific role or require it to be connected."
                ),
            )
        )

    repeated_connector_pin_scan = RepeatedConnectorPinScanEvidence(
        observed=observed,
        reviewed_connector_pins=reviewed_connector_pins,
        declared_references=reviewed_connector_references,
        peer_assignment_groups=reviewed_connector_peer_assignment_groups,
        return_comparison_groups=reviewed_connector_return_comparison_groups,
        supply_comparison_groups=reviewed_connector_supply_comparison_groups,
    )
    repeated_connector_pin_groups = repeated_connector_pin_scan.groups

    repeated_pin_evidence: set[str] = set()
    for group in repeated_connector_pin_groups:
        group_pin_keys = {pin.casefold() for pin in group.pins}
        if group_pin_keys and group_pin_keys <= unconnected_power_input_pin_keys:
            # The native power-input type provides the more specific open-pin finding.
            continue
        if (
            power_output_review_enabled
            and group_pin_keys
            and group_pin_keys <= unconnected_power_output_pin_keys
        ):
            # The native power-output type provides the more specific open-pin finding.
            continue
        found.append(
            RepeatedConnectorPinCandidate.from_source_evidence(
                RepeatedConnectorPinFindingEvidence(
                    scan=repeated_connector_pin_scan,
                    group=group,
                ),
                subject=f"{group.symbol}: {group.function}",
                message=connector_group_message(group),
            )
        )
        repeated_pin_evidence.update(group.pins)

    peer_assignment_scan = ConnectorPeerPinAssignmentScanEvidence(
        observed=observed,
        declared_references=reviewed_connector_references,
        peer_assignment_groups=reviewed_connector_peer_assignment_groups,
    )
    for group in peer_assignment_scan.outlier_findings:
        if {pin.casefold() for pin in group.outlier_pins} <= unconnected_power_input_pin_keys:
            # The typed power-input finding already identifies every open outlier pin.
            continue
        if (
            power_output_review_enabled
            and {pin.casefold() for pin in group.outlier_pins} <= unconnected_power_output_pin_keys
        ):
            # Keep the typed power-output finding when it is enabled.
            continue
        if any(
            set(group.assignments) <= set(specific_group.pins)
            for specific_group in repeated_connector_pin_groups
        ):
            # A source-matched role finding already gives the same peers' exact
            # per-pin net assignments and a more useful classification.
            continue
        if group.peer_identity_basis == "part_id":
            subject = f"PART_ID {group.peer_identity} pin {group.pin_number}"
            message = (
                "Fitted connector symbol aliases with this native PART_ID have an unconnected "
                "or minority assignment on the same generic pin, and their value, footprint, "
                "pin inventory, function, and electrical-type metadata match. Review the approved "
                "pinout and intentional per-port isolation; matching part identity does not prove "
                "the nets must be common."
            )
        else:
            subject = f"{group.symbol} pin {group.pin_number}"
            message = (
                "The same pin number on fitted instances of this exact connector symbol has "
                "an unconnected or minority assignment, and at least one peer has no "
                "meaningful native pin-function role. Review the approved pinout and any "
                "intentional per-port isolation; matching symbol contacts do not prove that "
                "their nets must be common."
            )
        found.append(
            ConnectorPeerPinAssignmentCandidate.from_source_evidence(
                ConnectorPeerPinAssignmentFindingEvidence(
                    scan=peer_assignment_scan,
                    finding=group,
                ),
                subject=subject,
                message=(
                    message
                    + (
                        " The comparison is scoped by a source-reviewed peer-assignment group."
                        if group.peer_assignment_group is not None
                        else ""
                    )
                ),
            )
        )

    for group in peer_assignment_scan.divergence_findings:
        if any(
            set(group.assignments) <= set(specific_group.pins)
            for specific_group in repeated_connector_pin_groups
        ):
            # Keep one finding when the higher-confidence role comparison
            # already covers every contact in this generic peer group.
            continue
        if group.peer_identity_basis == "part_id":
            subject = f"PART_ID {group.peer_identity} pin {group.pin_number}"
            message = (
                "Fitted connector symbol aliases with this native PART_ID assign a generic pin "
                "to different nets, and their value, footprint, pin inventory, function, and "
                "electrical-type metadata match. Review the approved pinout to decide whether "
                "these assignments should match or are intentionally independent; matching part "
                "identity does not establish a required connection."
            )
        else:
            subject = f"{group.symbol} pin {group.pin_number}"
            message = (
                "Fitted instances of this exact connector symbol assign the same pin number "
                "to different nets, and at least one instance has no meaningful native "
                "pin-function role. KiCad's generic Pin_N placeholder is treated as unknown. "
                "Review the approved pinout to decide whether these assignments should match "
                "or are intentionally independent; symbol identity alone does not establish "
                "a required connection."
            )
        found.append(
            ConnectorPeerPinAssignmentCandidate.from_source_evidence(
                ConnectorPeerPinAssignmentFindingEvidence(
                    scan=peer_assignment_scan,
                    finding=group,
                ),
                subject=subject,
                message=(
                    message
                    + (
                        " The comparison is scoped by a source-reviewed peer-assignment group."
                        if group.peer_assignment_group is not None
                        else ""
                    )
                ),
            )
        )

    for pin in unconnected_named_pins:
        # A repeated-function finding already reports missing members in its group.
        if pin.pin in repeated_pin_evidence:
            continue
        if pin.category == "supply":
            description = "supply"
            review = "whether it is intentionally unused or a power connection is missing"
        else:
            description = "return"
            review = (
                "whether it is intentionally unused or isolated, or a return connection is missing"
            )
        found.append(
            UnconnectedConnectorPinCandidate.from_source_evidence(
                pin,
                observed=observed,
                declared_connectors=reviewed_connector_references,
                reviewed_pins=reviewed_connector_pins,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    f"This source-matched project interface maps the connector contact as {description}, "
                    f"but it has no net assignment. Review {review}."
                    if pin.role_source == "project_interface"
                    else f"This named connector {description} pin has no net assignment. "
                    f"Review {review}."
                ),
            )
        )

    found.extend(
        all_open_generic_connector_peer_pin_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_pins,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_input_all_open_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_input_all_open_unanchored_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_output_all_open_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_output_all_open_unanchored_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_input_open_outlier_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_input_open_outlier_unanchored_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_output_open_outlier_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_generic_power_output_open_outlier_unanchored_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        unanchored_all_open_generic_connector_peer_pin_candidates(
            observed,
            reviewed_connector_references,
            reviewed_connector_pins,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_named_power_input_open_assignments(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_named_power_input_all_open(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_named_power_input_assignment_divergence(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_named_power_output_open_assignments(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_named_power_output_all_open(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(
        connector_named_power_output_assignment_divergence(
            observed,
            reviewed_connector_references,
            reviewed_connector_peer_assignment_groups,
        )
    )
    found.extend(unassigned_mapped_interface_signal_pins(observed, connector_coverage))
    found.extend(unassigned_mapped_interface_shield_pins(observed, connector_coverage))
    found.extend(unassigned_mapped_interface_other_pins(observed, connector_coverage))
    found.extend(mapped_other_contacts_on_named_rails(observed, connector_coverage))
    found.extend(mapped_supply_contacts_on_return_nets(observed, connector_coverage))
    found.extend(mapped_signal_contacts_on_named_rails(observed, connector_coverage))
    found.extend(mapped_distinct_signal_contacts_sharing_net(observed, connector_coverage))
    found.extend(mapped_repeated_signal_contacts_split_nets(observed, connector_coverage))
    found.extend(mapped_power_contact_sharing_candidates(observed, connector_coverage))
    found.extend(mapped_supply_contacts_split_nets(observed, connector_coverage))
    found.extend(mapped_return_contacts_split_nets(observed, connector_coverage))
    found.extend(mapped_cross_return_domain_candidates(observed, connector_coverage))
    found.extend(mapped_cross_supply_domain_candidates(observed, connector_coverage))
    found.extend(mapped_shield_contacts_on_return_nets(observed, connector_coverage))
    found.extend(mapped_shield_contacts_on_supply_rails(observed, connector_coverage))
    found.extend(mapped_shields_sharing_signal_nets(observed, connector_coverage))
    found.extend(mapped_signals_sharing_return_nets(observed, connector_coverage))
    found.extend(mapped_signals_sharing_supply_nets(observed, connector_coverage))
    found.extend(
        unassigned_mapped_interface_power_contacts(
            observed,
            connector_coverage,
            excluded_pins=frozenset(pin.casefold() for pin in repeated_pin_evidence),
        )
    )

    return tuple(found)

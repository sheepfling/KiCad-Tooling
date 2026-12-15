"""Translate connector return roles and cross-net return-domain patterns."""

from __future__ import annotations

from .component_return_pin_domains import component_return_pin_net_divergences
from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport
from .connector_return_domain_variants import connector_return_domain_variants
from .connector_return_pins import (
    connectors_without_connected_return,
    unconnected_named_connector_pins,
)
from .connector_return_signal_net import return_pin_protocol_signal_net_candidates
from .connector_return_supply import return_pin_positive_rail_candidates
from .design_lint_return_candidate_evidence import (
    ConnectorNoReturnEvidence,
    ConnectorReturnDomainsEvidence,
    NumberedReturnEvidence,
    ReturnDomainCandidate,
    UnroledReturnLabelsEvidence,
    connector_return_named_net_candidates,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .return_nets import return_label_groups_without_pin_roles, return_net_groups


def return_domain_candidates(
    observed: NetlistContract,
    *,
    connector_coverage: ConnectorCoverageReport | None = None,
    reviewed_connector_references: tuple[str, ...] = (),
) -> tuple[Candidate, ...]:
    """Build review prompts for disconnected and similarly named return domains."""
    reviewed_connector_pins = source_matched_connector_pin_evidence(
        observed,
        connector_coverage,
    )
    unconnected_named_pins = unconnected_named_connector_pins(
        observed,
        reviewed_connector_references,
        reviewed_connector_pins,
    )
    found: list[Candidate] = []
    found.extend(component_return_pin_net_divergences(observed, reviewed_connector_references))
    found.extend(
        return_pin_positive_rail_candidates(
            observed,
            connector_coverage=connector_coverage,
            reviewed_connector_references=reviewed_connector_references,
        )
    )
    found.extend(
        return_pin_protocol_signal_net_candidates(
            observed,
            connector_coverage=connector_coverage,
            reviewed_connector_references=reviewed_connector_references,
        )
    )
    connectors_with_unconnected_return = {
        item.pin.rsplit(".", 1)[0] for item in unconnected_named_pins if item.category == "return"
    }

    for group in connectors_without_connected_return(
        observed,
        reviewed_connector_references,
        reviewed_connector_pins,
    ):
        # A specifically named unconnected return is a more precise finding.
        if group.reference in connectors_with_unconnected_return:
            continue
        return_named_candidates = connector_return_named_net_candidates(group)
        message = (
            f"This connector has {group.connected_pin_count} connected non-shield pins, but no "
            "native symbol function or a source-matched project interface role identifies a connected "
            "ground/return. Review the approved "
            "pinout to determine whether one contact is a signal return or the interface is "
            "intentionally isolated."
        )
        if return_named_candidates:
            message += (
                " Some assigned net labels look return-related; their spelling does not "
                "identify the connector pin role."
            )
        found.append(
            ReturnDomainCandidate.from_source_evidence(
                ConnectorNoReturnEvidence(
                    observed=observed,
                    connector_coverage=connector_coverage,
                    reviewed_connector_references=reviewed_connector_references,
                    coverage=group,
                    return_named_net_candidates=return_named_candidates,
                ),
                subject=(
                    f"{group.reference}: return pin role not identified"
                    if return_named_candidates
                    else f"{group.reference}: no connected return"
                ),
                message=message,
            )
        )

    for group in return_net_groups(observed):
        found.append(
            ReturnDomainCandidate.from_source_evidence(
                NumberedReturnEvidence(observed=observed, group=group),
                subject=group.stem,
                message=(
                    "Separately numbered return nets may be intended as one return domain. "
                    "Review whether they are common, bonded, or intentionally isolated."
                ),
            )
        )

    for group in connector_return_domain_variants(observed, reviewed_connector_references):
        found.append(
            ReturnDomainCandidate.from_source_evidence(
                ConnectorReturnDomainsEvidence(
                    observed=observed,
                    group=group,
                    reviewed_connector_references=reviewed_connector_references,
                ),
                subject=group.stem,
                message=(
                    "Different connector identities assign passive native return-function pins to "
                    "separate nets. Review the approved interface and grounding requirements "
                    "to determine whether these domains should remain isolated, be bonded, or "
                    "be common; this heuristic does not require them to be joined."
                ),
            )
        )

    for group in return_label_groups_without_pin_roles(observed):
        found.append(
            ReturnDomainCandidate.from_source_evidence(
                UnroledReturnLabelsEvidence(observed=observed, group=group),
                subject=group.stem,
                message=(
                    "Multiple return-like net labels are assigned to pins whose exported symbol "
                    "functions do not identify a return. Review the connector pinout and decide "
                    "whether these domains are common, bonded, or intentionally isolated; labels "
                    "alone do not establish that they should be joined."
                ),
            )
        )

    return tuple(found)

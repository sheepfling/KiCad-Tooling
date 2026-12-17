"""Review mapped supply and return contacts assigned to one native net."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_mapped_shield_return_sharing import mapped_shield_return_shared_net_candidates
from .design_lint_connector_mapped_power_return_evidence import (
    MappedPowerReturnCandidate,
    MappedPowerReturnEvidence,
    unclassified_power_return_net,
)
from .design_lint_connector_mapped_shield_return_evidence import MappedShieldReturnCandidate
from .named_rail_roles import named_rail_role_clue
from .netlist_contract_models import NetlistContract


def mapped_supply_return_shared_net_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedPowerReturnCandidate, ...]:
    """Prompt on explicit role collisions without relying on net names."""
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        return ()
    dnp = {ref.casefold() for ref in observed.dnp_components}
    groups: dict[str, dict[str, list[ConnectorMappedPinEvidence]]] = defaultdict(
        lambda: {"supply": [], "return": []}
    )
    for _, contact in sorted(source_matched_connector_pin_evidence(observed, coverage).items()):
        if (
            contact.role not in {"supply", "return"}
            or contact.unconnected_reason is not None
            or len(contact.nets) != 1
            or contact.component_pin.rpartition(".")[0].casefold() in dnp
        ):
            continue
        groups[contact.nets[0]][contact.role].append(contact)
    return tuple(
        MappedPowerReturnCandidate.from_source(
            MappedPowerReturnEvidence(
                observed, coverage, net, tuple(roles["supply"]), tuple(roles["return"])
            )
        )
        for net, roles in sorted(groups.items())
        if roles["supply"] and roles["return"] and unclassified_power_return_net(observed, net)
    )


def mapped_shield_supply_shared_net_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedPowerReturnCandidate, ...]:
    """Review mapped shield and supply contacts on an unclassified native net."""
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        return ()
    dnp = {ref.casefold() for ref in observed.dnp_components}
    groups: dict[str, dict[str, list[ConnectorMappedPinEvidence]]] = defaultdict(
        lambda: {"supply": [], "shield": []}
    )
    for _, contact in sorted(source_matched_connector_pin_evidence(observed, coverage).items()):
        if (
            contact.role not in {"supply", "shield"}
            or contact.unconnected_reason is not None
            or len(contact.nets) != 1
            or contact.component_pin.rpartition(".")[0].casefold() in dnp
        ):
            continue
        groups[contact.nets[0]][contact.role].append(contact)
    return tuple(
        MappedPowerReturnCandidate.from_source(
            MappedPowerReturnEvidence(
                observed, coverage, net, tuple(roles["supply"]), tuple(roles["shield"]), "shield"
            )
        )
        for net, roles in sorted(groups.items())
        if roles["supply"]
        and roles["shield"]
        and unclassified_power_return_net(observed, net)
        and named_rail_role_clue(net) is None
    )


def mapped_power_contact_sharing_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedPowerReturnCandidate | MappedShieldReturnCandidate, ...]:
    """Collect mapped supply, return and shield contact-sharing reviews."""
    return (
        *mapped_supply_return_shared_net_candidates(observed, coverage),
        *mapped_shield_supply_shared_net_candidates(observed, coverage),
        *mapped_shield_return_shared_net_candidates(observed, coverage),
    )

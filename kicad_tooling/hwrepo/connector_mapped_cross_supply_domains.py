"""Review mapped supply domains split across different connector references."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage import source_matched_connector_supply_comparison_groups
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import partition_peer_assignments
from .connector_mapped_role_contacts import source_matched_role_contacts
from .connector_mapped_supply_comparison import cross_supply_pair_needs_review
from .design_lint_connector_mapped_cross_supply_evidence import (
    MappedCrossSupplyCandidate,
    MappedCrossSupplyEvidence,
)
from .netlist_contract_models import NetlistContract


def mapped_cross_supply_domain_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedCrossSupplyCandidate, ...]:
    """Review same-domain supplies with names that evade native role recognition."""
    if coverage is None:
        return ()
    scopes = source_matched_connector_supply_comparison_groups(observed, coverage)
    groups: dict[str, list[ConnectorMappedPinEvidence]] = defaultdict(list)
    for contact in source_matched_role_contacts(observed, coverage, "supply"):
        groups[str(contact.voltage_domain)].append(contact)
    candidates: list[MappedCrossSupplyCandidate] = []
    for domain, contacts in sorted(groups.items()):
        by_pin = {item.component_pin: item for item in contacts}
        assignments = {pin: item.nets for pin, item in by_pin.items()}
        for partition in partition_peer_assignments(assignments, scopes):
            pins = tuple(sorted(partition.assignments_by_pin))
            selected = tuple(by_pin[pin] for pin in pins)
            nets = tuple(sorted({item.nets[0] for item in selected}))
            participants = {
                item.component_pin
                for index, first in enumerate(selected)
                for second in selected[index + 1 :]
                if cross_supply_pair_needs_review(first, second)
                for item in (first, second)
            }
            if not participants:
                continue
            selected = tuple(item for item in selected if item.component_pin in participants)
            pins = tuple(item.component_pin for item in selected)
            nets = tuple(sorted({item.nets[0] for item in selected}))
            source = MappedCrossSupplyEvidence(observed, coverage, selected)
            candidates.append(
                MappedCrossSupplyCandidate.from_source(
                    source,
                    subject=f"Mapped supply domain {domain} spans native nets {', '.join(nets)}",
                    message=(
                        f"Source-matched connector contacts {', '.join(pins)} share mapped supply "
                        f"domain {domain} but use separate native nets {', '.join(nets)}. Review "
                        "whether a common connection, explicit bond, or isolation is intended. "
                        "A shared domain does not establish a required bond or PCB copper continuity."
                    ),
                )
            )
    return tuple(candidates)

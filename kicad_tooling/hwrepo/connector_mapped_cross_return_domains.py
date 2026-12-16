"""Review mapped return domains split across different connector references."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage import source_matched_connector_return_comparison_groups
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import (
    is_return_function,
    partition_peer_assignments,
    pin_function_is_generic,
)
from .connector_mapped_role_contacts import source_matched_role_contacts
from .design_lint_connector_mapped_cross_return_evidence import (
    MappedCrossReturnCandidate,
    MappedCrossReturnEvidence,
)
from .netlist_contract_models import NetlistContract


def mapped_cross_return_domain_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedCrossReturnCandidate, ...]:
    """Review same-domain returns with names that evade native role recognition."""
    if coverage is None:
        return ()
    scopes = source_matched_connector_return_comparison_groups(observed, coverage)
    groups: dict[str, list[ConnectorMappedPinEvidence]] = defaultdict(list)
    for contact in source_matched_role_contacts(observed, coverage, "return"):
        groups[str(contact.voltage_domain)].append(contact)
    candidates: list[MappedCrossReturnCandidate] = []
    for domain, contacts in sorted(groups.items()):
        by_pin = {item.component_pin: item for item in contacts}
        assignments = {pin: item.nets for pin, item in by_pin.items()}
        for partition in partition_peer_assignments(assignments, scopes):
            pins = tuple(sorted(partition.assignments_by_pin))
            selected = tuple(by_pin[pin] for pin in pins)
            nets = tuple(sorted({item.nets[0] for item in selected}))
            if len({pin.rpartition(".")[0] for pin in pins}) < 2 or len(nets) < 2:
                continue
            if not any(
                not pin_function_is_generic(item.symbol_function)
                and not is_return_function(item.symbol_function or "")
                for item in selected
            ):
                continue
            source = MappedCrossReturnEvidence(observed, coverage, selected)
            candidates.append(
                MappedCrossReturnCandidate.from_source(
                    source,
                    subject=f"Mapped return domain {domain} spans native nets {', '.join(nets)}",
                    message=(
                        f"Source-matched connector contacts {', '.join(pins)} share mapped return "
                        f"domain {domain} but use separate native nets {', '.join(nets)}. Review "
                        "whether a common connection, explicit bond, or isolation is intended. "
                        "A shared domain does not establish a required bond or PCB copper continuity."
                    ),
                )
            )
    return tuple(candidates)

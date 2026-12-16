"""Review named contacts in one mapped supply domain on separate native nets."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .design_lint_connector_mapped_supply_split_evidence import (
    MappedSupplySplitCandidate,
    MappedSupplySplitEvidence,
    source_matched_supply_contacts,
)
from .netlist_contract_models import NetlistContract


def mapped_supply_contacts_split_nets(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedSupplySplitCandidate, ...]:
    """Review split domains within one connector when named functions bypass generic grouping."""
    if coverage is None:
        return ()
    groups: dict[tuple[str, str], list[ConnectorMappedPinEvidence]] = defaultdict(list)
    for contact in source_matched_supply_contacts(observed, coverage):
        reference = contact.component_pin.rpartition(".")[0]
        groups[reference, str(contact.voltage_domain)].append(contact)

    candidates: list[MappedSupplySplitCandidate] = []
    for (reference, domain), contacts in sorted(groups.items()):
        pins = tuple(sorted(contacts, key=lambda item: item.component_pin))
        nets = tuple(sorted({net for item in pins for net in item.nets}))
        if len(pins) < 2 or len(nets) < 2:
            continue
        if all(pin_function_is_generic(item.symbol_function) for item in pins):
            continue
        source = MappedSupplySplitEvidence(observed=observed, coverage=coverage, contacts=pins)
        candidates.append(
            MappedSupplySplitCandidate.from_source(
                source,
                subject=f"{reference}: mapped supply domain {domain} spans native nets {', '.join(nets)}",
                message=(
                    f"The project interface map classifies {', '.join(item.component_pin for item in pins)} "
                    f"in supply domain {domain}, but the native netlist assigns them to {', '.join(nets)}. "
                    "Review whether these contacts share a rail or have intentional switching, isolation, "
                    "or independent sources. A shared domain does not require direct connection; "
                    "this check does not establish PCB copper continuity."
                ),
            )
        )
    return tuple(candidates)

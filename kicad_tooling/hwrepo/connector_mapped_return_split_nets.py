"""Review named return contacts in one mapped domain on separate native nets."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .connector_mapped_role_contacts import source_matched_role_contacts
from .design_lint_connector_mapped_role_split_evidence import (
    MappedReturnSplitCandidate,
    MappedRoleSplitEvidence,
)
from .netlist_contract_models import NetlistContract


def mapped_return_contacts_split_nets(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[MappedReturnSplitCandidate, ...]:
    """Review named returns within a connector and exact authored domain."""
    if coverage is None:
        return ()
    groups: dict[tuple[str, str], list[ConnectorMappedPinEvidence]] = defaultdict(list)
    for contact in source_matched_role_contacts(observed, coverage, "return"):
        groups[contact.component_pin.rpartition(".")[0], str(contact.voltage_domain)].append(
            contact
        )

    candidates: list[MappedReturnSplitCandidate] = []
    for (reference, domain), contacts in sorted(groups.items()):
        pins = tuple(sorted(contacts, key=lambda item: item.component_pin))
        nets = tuple(sorted({net for item in pins for net in item.nets}))
        if len(pins) < 2 or len(nets) < 2:
            continue
        if all(pin_function_is_generic(item.symbol_function) for item in pins):
            continue
        source = MappedRoleSplitEvidence(observed, coverage, "return", pins)
        candidates.append(
            MappedReturnSplitCandidate.from_source(
                source,
                subject=f"{reference}: mapped return domain {domain} spans native nets {', '.join(nets)}",
                message=(
                    f"The project interface map classifies {', '.join(item.component_pin for item in pins)} "
                    f"in return domain {domain}, but the native netlist assigns them to {', '.join(nets)}. "
                    "Review whether these returns should be common, bonded through an explicit circuit, "
                    "or intentionally isolated. A shared domain does not require direct connection; "
                    "this check does not establish PCB copper continuity."
                ),
            )
        )
    return tuple(candidates)

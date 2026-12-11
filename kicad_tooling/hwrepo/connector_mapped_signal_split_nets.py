"""Review repeated mapped signal contacts assigned to separate schematic nets."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_connector_mapped_signal_candidate_evidence import (
    MAPPED_SIGNALS_SPLIT_NETS_RULE_ID,
    MappedConnectorSignalCandidate,
    MappedConnectorSignalFindingEvidence,
    source_matched_generic_connector_signal_contacts,
)
from .netlist_contract_models import NetlistContract

RULE_ID = MAPPED_SIGNALS_SPLIT_NETS_RULE_ID


def mapped_repeated_signal_contacts_split_nets(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> tuple[MappedConnectorSignalCandidate, ...]:
    """Review repeated source-mapped signal contacts assigned to different nets."""
    if coverage is None or coverage.status != "COMPLETE":
        return ()

    contacts_by_signal: dict[tuple[str, str], list[ConnectorMappedPinEvidence]] = defaultdict(list)
    for mapped in source_matched_generic_connector_signal_contacts(observed, coverage):
        reference, _separator, _pin_number = mapped.component_pin.rpartition(".")
        contacts_by_signal[
            (reference.casefold(), mapped.interface_signal.strip().casefold())
        ].append(mapped)

    candidates: list[MappedConnectorSignalCandidate] = []
    for (_reference_key, _signal_key), contacts in sorted(contacts_by_signal.items()):
        pins = tuple(sorted({item.component_pin for item in contacts}))
        nets = tuple(sorted({net for item in contacts for net in item.nets}))
        if len(pins) < 2 or len(nets) < 2:
            continue

        reference = min(
            {item.component_pin.rpartition(".")[0] for item in contacts},
            key=lambda item: (item.casefold(), item),
        )
        signal_name = min(
            {item.interface_signal.strip() for item in contacts},
            key=lambda item: (item.casefold(), item),
        )
        source_evidence = MappedConnectorSignalFindingEvidence(
            observed=observed,
            coverage=coverage,
            rule_id=RULE_ID,
            component_reference=reference,
            contacts=tuple(sorted(contacts, key=lambda item: item.component_pin)),
        )
        candidates.append(
            MappedConnectorSignalCandidate.from_source_evidence(
                source_evidence,
                subject=(
                    f"{reference}: mapped signal {signal_name} spans native nets "
                    f"{', '.join(source_evidence.assigned_nets)}"
                ),
                message=(
                    f"The source-matched connector map assigns {signal_name} to contacts "
                    f"{', '.join(source_evidence.component_pins)}, while the native netlist places "
                    "those contacts on different nets "
                    f"({', '.join(source_evidence.assigned_nets)}). Review whether the contacts are "
                    "intentionally split, connected through an explicit circuit, or expected "
                    "to share one schematic net. A repeated map name is a review clue, not "
                    "proof that direct commoning is required, and this check does not establish "
                    "PCB copper continuity."
                ),
            )
        )
    return tuple(candidates)

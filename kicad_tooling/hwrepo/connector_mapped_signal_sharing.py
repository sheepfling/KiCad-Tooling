"""Review distinct mapped connector signals assigned to one native net."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_connector_mapped_signal_candidate_evidence import (
    MAPPED_SIGNALS_SHARE_NET_RULE_ID,
    MappedConnectorSignalCandidate,
    MappedConnectorSignalFindingEvidence,
    source_matched_generic_connector_signal_contacts,
)
from .netlist_contract_models import NetlistContract

RULE_ID = MAPPED_SIGNALS_SHARE_NET_RULE_ID


def mapped_distinct_signal_contacts_sharing_net(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> tuple[MappedConnectorSignalCandidate, ...]:
    """Review distinct mapped signal names that share one schematic net."""
    if coverage is None or coverage.status != "COMPLETE":
        return ()

    contacts_by_reference_and_net: dict[tuple[str, str], list[ConnectorMappedPinEvidence]] = (
        defaultdict(list)
    )
    for mapped in source_matched_generic_connector_signal_contacts(observed, coverage):
        reference, _separator, _pin_number = mapped.component_pin.rpartition(".")
        contacts_by_reference_and_net[(reference, mapped.nets[0])].append(mapped)

    candidates: list[MappedConnectorSignalCandidate] = []
    for (reference, net_name), contacts in sorted(contacts_by_reference_and_net.items()):
        names_by_key: dict[str, str] = {}
        for contact in contacts:
            signal_name = contact.interface_signal.strip()
            key = signal_name.casefold()
            current = names_by_key.get(key)
            if current is None or signal_name < current:
                names_by_key[key] = signal_name
        signal_names = tuple(
            sorted(names_by_key.values(), key=lambda name: (name.casefold(), name))
        )
        if len(signal_names) < 2:
            continue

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
                    f"{reference}: distinct mapped signals {', '.join(signal_names)} "
                    f"share native net {net_name}"
                ),
                message=(
                    f"The source-matched connector map names {', '.join(signal_names)} as distinct "
                    f"signal contacts, while the native netlist assigns them to the same net "
                    f"({net_name}). Review whether the signals are intentionally tied or whether "
                    "the map or net assignment needs correction. Distinct map names do not prove "
                    "that the signals must be electrically separate; this review does not infer "
                    "signal direction, voltage, or PCB copper continuity."
                ),
            )
        )
    return tuple(candidates)

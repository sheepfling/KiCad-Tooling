"""Review distinct mapped connector signals assigned to one native net."""

from __future__ import annotations

from collections import defaultdict

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .design_lint_connector_mapped_signal_candidate_evidence import (
    MappedConnectorSignalCandidate,
    MappedConnectorSignalFindingEvidence,
    MappedSignalCandidateRuleId,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract

RULE_ID: MappedSignalCandidateRuleId = "connector.mapped_signals_share_net"


def mapped_distinct_signal_contacts_sharing_net(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> tuple[Candidate, ...]:
    """Review distinct mapped signal names that share one schematic net."""
    if coverage is None or coverage.status != "COMPLETE":
        return ()

    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    contacts_by_reference_and_net: dict[tuple[str, str], list[ConnectorMappedPinEvidence]] = (
        defaultdict(list)
    )
    for pin, mapped in sorted(source_matched_connector_pin_evidence(observed, coverage).items()):
        reference, separator, _pin_number = pin.rpartition(".")
        if (
            not separator
            or mapped.role != "signal"
            or mapped.unconnected_reason is not None
            or reference.casefold() in dnp_references
            or not pin_function_is_generic(mapped.symbol_function)
            or len(mapped.nets) != 1
        ):
            continue

        if not mapped.interface_signal.strip():
            continue
        contacts_by_reference_and_net[(reference, mapped.nets[0])].append(mapped)

    candidates: list[Candidate] = []
    for (reference, net_name), contacts in sorted(contacts_by_reference_and_net.items()):
        signals_by_key: dict[str, str] = {}
        for mapped in contacts:
            signal_name = mapped.interface_signal.strip()
            key = signal_name.casefold()
            current = signals_by_key.get(key)
            if current is None or signal_name < current:
                signals_by_key[key] = signal_name
        signal_names = tuple(
            sorted(signals_by_key.values(), key=lambda name: (name.casefold(), name))
        )
        if len(signal_names) < 2:
            continue

        source_evidence = MappedConnectorSignalFindingEvidence(
            observed=observed,
            coverage=coverage,
            rule_id=RULE_ID,
            reference=reference,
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

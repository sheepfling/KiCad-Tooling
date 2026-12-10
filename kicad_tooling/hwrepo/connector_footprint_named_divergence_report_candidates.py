"""Capture and rebuild named footprint-divergence report candidates."""

from __future__ import annotations

from .connector_footprint_named_divergence_report_models import (
    ConnectorFootprintNamedDivergenceCandidateSource,
    ConnectorFootprintNamedDivergencePeerSource,
    ConnectorFootprintNamedDivergenceReportRuleId,
)
from .design_lint_connector_footprint_named_divergence_evidence import (
    ConnectorFootprintNamedDivergenceCandidate,
    connector_footprint_named_divergence_message,
    connector_footprint_named_divergence_subject,
)
from .design_lint_types import Candidate


def connector_footprint_named_divergence_report_source(
    candidate: ConnectorFootprintNamedDivergenceCandidate,
) -> ConnectorFootprintNamedDivergenceCandidateSource:
    """Retain the exact native peer rows behind a named divergence finding."""
    match candidate.rule_id:
        case (
            "connector.footprint_named_power_input_assignment_divergence"
            | "connector.footprint_named_power_output_assignment_divergence"
            | "connector.footprint_named_signal_assignment_divergence"
            | "connector.footprint_named_passive_assignment_divergence"
            | "connector.footprint_passive_supply_assignment_divergence"
        ):
            rule_id: ConnectorFootprintNamedDivergenceReportRuleId = candidate.rule_id
        case _:
            raise ValueError("Named-divergence report rows require a standard named rule")

    divergence = candidate.source_evidence.divergence
    observed = divergence.source.observed
    components = {key.casefold(): value for key, value in observed.components.items()}
    symbols = {key.casefold(): value for key, value in observed.component_symbols.items()}
    inventories = {key.casefold(): value for key, value in observed.component_pin_numbers.items()}
    functions = {key.casefold(): value for key, value in observed.pin_functions.items()}
    electrical_types = {
        key.casefold(): value for key, value in observed.pin_electrical_types.items()
    }
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    peer_sources: list[ConnectorFootprintNamedDivergencePeerSource] = []
    for pin, assignments in sorted(
        divergence.assignments.items(), key=lambda item: (item[0].casefold(), item[0])
    ):
        reference = pin.rpartition(".")[0]
        reference_key = reference.casefold()
        component = components.get(reference_key)
        symbol = symbols.get(reference_key)
        inventory = inventories.get(reference_key)
        pin_function = functions.get(pin.casefold())
        electrical_type = electrical_types.get(pin.casefold())
        if (
            component is None
            or symbol is None
            or inventory is None
            or pin_function is None
            or electrical_type is None
            or len(assignments) != 1
        ):
            raise ValueError("Named-divergence report rows need complete current peer metadata")
        peer_sources.append(
            ConnectorFootprintNamedDivergencePeerSource(
                pin=pin,
                symbol=symbol,
                part_id=component.part_id,
                value=component.value.strip(),
                footprint=component.footprint.strip(),
                pin_function=pin_function,
                pin_electrical_type=electrical_type,
                assigned_net=assignments[0],
                inventory_pin_numbers=inventory,
                is_dnp=reference_key in dnp_references,
            )
        )
    return ConnectorFootprintNamedDivergenceCandidateSource(
        rule_id=rule_id,
        value=divergence.value,
        footprint=divergence.footprint,
        pin_number=divergence.pin_number,
        pin_function=divergence.pin_function,
        pin_electrical_type=divergence.pin_electrical_type,
        peer_assignments=tuple(peer_sources),
        common_anchor_pin_numbers=divergence.common_anchor_pin_numbers,
        peer_assignment_group=divergence.peer_assignment_group,
        peer_assignment_basis=divergence.peer_assignment_basis,
    )


def connector_footprint_named_divergence_report_candidate(
    source: ConnectorFootprintNamedDivergenceCandidateSource,
) -> Candidate:
    """Rebuild the existing finding projection from its typed native peer rows."""
    evidence: dict[str, tuple[str, ...]] = {
        "value": (source.value,),
        "footprint": (source.footprint,),
        "pin_number": (source.pin_number,),
        "pin_function": (source.pin_function,),
        "pin_electrical_type": (source.pin_electrical_type.strip().casefold(),),
        "assignments": tuple(f"{peer.pin}={peer.assigned_net}" for peer in source.peer_assignments),
        "symbols": tuple(
            sorted(
                {peer.symbol for peer in source.peer_assignments},
                key=lambda item: (item.casefold(), item),
            )
        ),
        "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
    }
    if source.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (source.peer_assignment_group,)
        evidence["peer_assignment_basis"] = source.peer_assignment_basis
    return Candidate(
        rule_id=source.rule_id,
        subject=connector_footprint_named_divergence_subject(
            source.value,
            source.footprint,
            source.pin_number,
            source.pin_function,
        ),
        message=connector_footprint_named_divergence_message(
            source.rule_id,
            source.peer_assignment_group,
        ),
        evidence=evidence,
    )

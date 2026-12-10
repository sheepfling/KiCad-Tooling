"""Capture and replay named connector open-outlier report candidates."""

from __future__ import annotations

from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_footprint_named_open_report_models import (
    ConnectorFootprintNamedOpenAnchorAssignmentSource,
    ConnectorFootprintNamedOpenAnchorSource,
    ConnectorFootprintNamedOpenCandidateSource,
    ConnectorFootprintNamedOpenPeerSource,
    ConnectorFootprintNamedOpenPinMetadataSource,
)
from .design_lint_connector_footprint_named_open_evidence import (
    ConnectorNamedOpenCandidate,
    connector_named_open_message,
    connector_named_open_subject,
    project_connector_named_open_fields,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_pin_assignments import (
    netlist_observed_pin_numbers_by_reference,
    netlist_pin_net_assignments,
)


def connector_footprint_named_open_report_source(
    candidate: ConnectorNamedOpenCandidate,
) -> ConnectorFootprintNamedOpenCandidateSource:
    """Capture complete peer identity, target assignments, metadata, and anchors."""
    evidence = candidate.source_evidence
    item = evidence.item
    observed = evidence.scan.source.observed
    assignments_by_pin = netlist_pin_net_assignments(observed)
    observed_numbers = netlist_observed_pin_numbers_by_reference(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    peers: list[ConnectorFootprintNamedOpenPeerSource] = []
    references: list[str] = []
    for pin, retained_assignments in sorted(item.assignments.items()):
        reference, separator, _pin_number = pin.rpartition(".")
        if not separator or not reference:
            raise ValueError("Named open source pins need native reference.pin identities")
        component = lookup_unique_casefold(observed.components, reference)
        symbol = lookup_unique_casefold(observed.component_symbols, reference)
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if component is None or symbol is None or inventory is None:
            raise ValueError("Named open report rows require complete native peer identity")
        native_assignments = assignments_by_pin.get(pin.casefold(), ())
        if tuple(retained_assignments) != native_assignments:
            raise ValueError("Named open assignments must match the captured native netlist")
        metadata_rows: list[ConnectorFootprintNamedOpenPinMetadataSource] = []
        for number in inventory:
            native_pin = f"{reference}.{number}"
            pin_function = lookup_unique_casefold(observed.pin_functions, native_pin)
            electrical_type = lookup_unique_casefold(observed.pin_electrical_types, native_pin)
            if pin_function is None or electrical_type is None:
                raise ValueError("Named open report rows require complete native pin metadata")
            metadata_rows.append(
                ConnectorFootprintNamedOpenPinMetadataSource(
                    pin_number=number,
                    pin_function=pin_function,
                    pin_electrical_type=electrical_type,
                )
            )
        references.append(reference)
        peers.append(
            ConnectorFootprintNamedOpenPeerSource(
                reference=reference,
                assignments=tuple(retained_assignments),
                symbol=symbol,
                value=component.value,
                footprint=component.footprint,
                part_id=component.part_id,
                inventory_pin_numbers=tuple(inventory),
                observed_pin_numbers=tuple(
                    sorted(
                        observed_numbers.get(reference.casefold(), frozenset()),
                        key=lambda value: (value.casefold(), value),
                    )
                ),
                pin_metadata=tuple(metadata_rows),
                is_dnp=reference.casefold() in dnp_references,
            )
        )

    anchors: list[ConnectorFootprintNamedOpenAnchorSource] = []
    for anchor_number in item.common_anchor_pin_numbers:
        anchor_assignments: list[ConnectorFootprintNamedOpenAnchorAssignmentSource] = []
        for reference in references:
            pin = f"{reference}.{anchor_number}"
            nets = assignments_by_pin.get(pin.casefold(), ())
            if len(nets) != 1:
                raise ValueError("Named open anchors need one exact common native net")
            anchor_assignments.append(
                ConnectorFootprintNamedOpenAnchorAssignmentSource(pin=pin, net=nets[0])
            )
        anchors.append(
            ConnectorFootprintNamedOpenAnchorSource(
                pin_number=anchor_number,
                assignments=tuple(anchor_assignments),
            )
        )

    source = ConnectorFootprintNamedOpenCandidateSource(
        rule_id=evidence.rule_id,
        value=item.value,
        footprint=item.footprint,
        pin_number=item.pin_number,
        pin_function=item.pin_function,
        pin_electrical_type=item.pin_electrical_type,
        peers=tuple(peers),
        symbols=item.symbols,
        common_anchors=tuple(anchors),
        peer_assignment_group=item.peer_assignment_group,
        peer_assignment_basis=item.peer_assignment_basis,
    )
    projection = project_connector_footprint_named_open_report_source(source)
    if candidate.rule_id != projection.rule_id or candidate.evidence != projection.evidence:
        raise ValueError("Named open report source must match its current candidate projection")
    return source


def project_connector_footprint_named_open_report_source(
    source: ConnectorFootprintNamedOpenCandidateSource,
) -> CandidateEvidenceProjection:
    """Project retained named-open source facts into the live finding fields."""
    assignments = {
        f"{peer.reference}.{source.pin_number}": peer.assignments for peer in source.peers
    }
    open_pins = tuple(pin for pin, nets in assignments.items() if not nets)
    return project_connector_named_open_fields(
        rule_id=source.rule_id,
        value=source.value,
        footprint=source.footprint,
        pin_number=source.pin_number,
        pin_function=source.pin_function,
        pin_electrical_type=source.pin_electrical_type,
        assignments=assignments,
        open_pins=open_pins,
        symbols=source.symbols,
        common_anchor_pin_numbers=tuple(item.pin_number for item in source.common_anchors),
        peer_assignment_group=source.peer_assignment_group,
        peer_assignment_basis=source.peer_assignment_basis,
    )


def connector_footprint_named_open_report_candidate(
    source: ConnectorFootprintNamedOpenCandidateSource,
) -> Candidate:
    """Rebuild one named-open finding from its retained native source rows."""
    projection = project_connector_footprint_named_open_report_source(source)
    return Candidate(
        rule_id=projection.rule_id,
        subject=connector_named_open_subject(
            value=source.value,
            footprint=source.footprint,
            pin_number=source.pin_number,
            pin_function=source.pin_function,
            rule_id=source.rule_id,
        ),
        message=connector_named_open_message(
            rule_id=source.rule_id,
            peer_assignment_group=source.peer_assignment_group,
        ),
        evidence=projection.evidence,
    )

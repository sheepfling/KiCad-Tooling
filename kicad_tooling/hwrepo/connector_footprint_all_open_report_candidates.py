"""Capture and rebuild typed named connector all-open report candidates."""

from __future__ import annotations

from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_footprint_all_open_report_models import (
    ConnectorFootprintAllOpenAnchorAssignmentSource,
    ConnectorFootprintAllOpenAnchorSource,
    ConnectorFootprintAllOpenCandidateSource,
    ConnectorFootprintAllOpenKind,
    ConnectorFootprintAllOpenPeerSource,
    ConnectorFootprintAllOpenRuleId,
)
from .connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinNamedAllOpen,
    ConnectorFootprintPeerPinScan,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_pin_assignments import (
    netlist_observed_pin_numbers_by_reference,
    netlist_pin_net_assignments,
)


def connector_footprint_all_open_report_source(
    scan: ConnectorFootprintPeerPinScan,
    item: ConnectorFootprintPeerPinNamedAllOpen,
    kind: ConnectorFootprintAllOpenKind,
) -> ConnectorFootprintAllOpenCandidateSource:
    """Capture native peer, inventory, open-pin, and common-anchor source facts."""
    if item not in scan.named_all_open:
        raise ValueError("Named all-open report source must belong to its peer scan")
    observed = scan.source.observed
    assignments_by_pin = netlist_pin_net_assignments(observed)
    observed_numbers = netlist_observed_pin_numbers_by_reference(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    peer_rows: list[ConnectorFootprintAllOpenPeerSource] = []
    for pin, retained_assignments in sorted(
        item.assignments.items(), key=lambda entry: (entry[0].casefold(), entry[0])
    ):
        reference, separator, _pin_number = pin.rpartition(".")
        if not separator or not reference:
            raise ValueError("Named all-open source pins need native reference.pin identities")
        component = lookup_unique_casefold(observed.components, reference)
        symbol = lookup_unique_casefold(observed.component_symbols, reference)
        inventory = lookup_unique_casefold(observed.component_pin_numbers, reference)
        pin_function = lookup_unique_casefold(observed.pin_functions, pin)
        electrical_type = lookup_unique_casefold(observed.pin_electrical_types, pin)
        if (
            component is None
            or symbol is None
            or inventory is None
            or pin_function is None
            or electrical_type is None
        ):
            raise ValueError("Named all-open report rows require complete native peer identity")
        native_assignments = assignments_by_pin.get(pin.casefold(), ())
        if tuple(retained_assignments) != native_assignments:
            raise ValueError("Named all-open assignments must match the captured native netlist")
        peer_rows.append(
            ConnectorFootprintAllOpenPeerSource(
                pin=pin,
                assignments=tuple(retained_assignments),
                pin_function=pin_function,
                pin_electrical_type=electrical_type,
                symbol=symbol,
                part_id=component.part_id,
                value=component.value,
                footprint=component.footprint,
                inventory_pin_numbers=tuple(inventory),
                observed_pin_numbers=tuple(
                    sorted(
                        observed_numbers.get(reference.casefold(), frozenset()),
                        key=lambda value: (value.casefold(), value),
                    )
                ),
                is_dnp=reference.casefold() in dnp_references,
            )
        )

    anchors: list[ConnectorFootprintAllOpenAnchorSource] = []
    for pin_number in item.common_anchor_pin_numbers:
        anchor_assignments: list[ConnectorFootprintAllOpenAnchorAssignmentSource] = []
        for peer in peer_rows:
            reference = peer.pin.rpartition(".")[0]
            pin = f"{reference}.{pin_number}"
            nets = assignments_by_pin.get(pin.casefold(), ())
            if not nets or len(set(nets)) != 1:
                raise ValueError("Named all-open anchor rows need one exact common native net")
            anchor_assignments.append(
                ConnectorFootprintAllOpenAnchorAssignmentSource(pin=pin, net=nets[0])
            )
        anchors.append(
            ConnectorFootprintAllOpenAnchorSource(
                pin_number=pin_number,
                assignments=tuple(anchor_assignments),
            )
        )

    return ConnectorFootprintAllOpenCandidateSource(
        rule_id=connector_footprint_all_open_rule_id(kind),
        value=item.value,
        footprint=item.footprint,
        pin_number=item.pin_number,
        pin_function=item.pin_function,
        pin_electrical_type=item.pin_electrical_type,
        peer_assignments=tuple(peer_rows),
        shared_anchors=tuple(anchors),
        peer_assignment_group=item.peer_assignment_group,
        peer_assignment_basis=item.peer_assignment_basis,
    )


def connector_footprint_all_open_rule_id(
    kind: ConnectorFootprintAllOpenKind,
) -> ConnectorFootprintAllOpenRuleId:
    """Return the stable rule identifier for one named all-open role."""
    match kind:
        case "power_input":
            return "connector.footprint_named_power_input_all_open"
        case "power_output":
            return "connector.footprint_named_power_output_all_open"
        case "signal":
            return "connector.footprint_named_signal_all_open"
        case "passive_supply":
            return "connector.footprint_passive_supply_all_open"


def project_connector_footprint_all_open_report_source(
    source: ConnectorFootprintAllOpenCandidateSource,
) -> CandidateEvidenceProjection:
    """Project exact source rows into the established serialized evidence shape."""
    assignments = tuple(item.pin for item in source.peer_assignments)
    evidence: dict[str, tuple[str, ...]] = {
        "value": (source.value,),
        "footprint": (source.footprint,),
        "pin_number": (source.pin_number,),
        "pin_function": (source.pin_function,),
        "pin_electrical_type": (source.pin_electrical_type.strip().casefold(),),
        "assignments": tuple(f"{pin}=<unassigned>" for pin in assignments),
        "open_pins": assignments,
        "symbols": tuple(
            sorted(
                {item.symbol for item in source.peer_assignments},
                key=lambda value: (value.casefold(), value),
            )
        ),
        "common_anchor_pin_numbers": tuple(item.pin_number for item in source.shared_anchors),
    }
    if source.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (source.peer_assignment_group,)
        evidence["peer_assignment_basis"] = source.peer_assignment_basis
    return CandidateEvidenceProjection(rule_id=source.rule_id, evidence=evidence)


def connector_footprint_all_open_report_subject(
    source: ConnectorFootprintAllOpenCandidateSource,
) -> str:
    """Format the stable subject shared by scan and report routes."""
    return f"{source.value} [{source.footprint}] pin {source.pin_number} ({source.pin_function})"


def connector_footprint_all_open_report_message(
    source: ConnectorFootprintAllOpenCandidateSource,
) -> str:
    """Render the existing role-specific review prompt from retained source context."""
    match source.rule_id:
        case "connector.footprint_named_power_input_all_open":
            message = (
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This explicitly named "
                "power-input contact is unassigned on every compared peer while a separate pin "
                "has one common assigned net. Review the approved pinout and intended port use; "
                "an unused or isolated input may be intentional, and similarity does not prove "
                "that it must connect."
            )
        case "connector.footprint_named_power_output_all_open":
            message = (
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This explicitly named "
                "power-output contact is unassigned on every compared peer while a separate pin "
                "has one common assigned net. Review the approved pinout and intended port use; "
                "an unused or isolated output may be intentional, and similarity does not prove "
                "that it must connect."
            )
        case "connector.footprint_named_signal_all_open":
            message = (
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This explicitly named "
                "signal contact is unassigned on every compared peer while a separate pin has "
                "one common assigned net. Review the approved pinout and intended port use; an "
                "unused or isolated signal may be intentional, and similarity does not prove "
                "that it must connect."
            )
        case "connector.footprint_passive_supply_all_open":
            message = (
                "Fitted connectors with distinct native symbols share the same value, footprint, "
                "complete pin inventory, and matching per-pin metadata. This named supply contact "
                "is passive and unassigned on every compared peer while a separate pin has one "
                "common assigned net. Review the approved pinout and intended port use; an unused "
                "or isolated contact may be intentional, and similarity does not prove that it "
                "must connect."
            )
    if source.peer_assignment_group is not None:
        message += " The comparison is scoped to a source-reviewed peer-assignment group."
    return message


def connector_footprint_all_open_report_candidate(
    source: ConnectorFootprintAllOpenCandidateSource,
) -> Candidate:
    """Rebuild one live-equivalent candidate from serialized native source rows."""
    projection = project_connector_footprint_all_open_report_source(source)
    return Candidate(
        rule_id=projection.rule_id,
        subject=connector_footprint_all_open_report_subject(source),
        message=connector_footprint_all_open_report_message(source),
        evidence=projection.evidence,
    )

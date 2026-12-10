"""Convert generic component-peer source rows to the canonical report candidate."""

from __future__ import annotations

from typing import assert_never

from .component_peer_pin_identity import component_peer_pin_identity_context
from .component_peer_pin_models import (
    ComponentPeerPinAnchorSource,
    ComponentPeerPinAssignmentSource,
    ComponentPeerPinObservedAssignmentSource,
    ComponentPeerPowerInputAssignmentSource,
    ComponentPeerPowerInputIdentitySource,
    ComponentPeerUnconnectedPinSource,
    GenericPeerPinAssignmentOutlierSource,
    GenericPowerInputDivergenceSource,
)
from .component_peer_pin_source_models import ComponentPeerPinIdentitySource
from .component_peer_pin_scan import PeerPinAssignmentOutlier
from .component_peer_pin_source_types import PeerPinComponentIdentity, PeerPinSharedAnchor
from .design_lint_component_peer_candidate_evidence import (
    GenericPeerPinCandidate,
    GenericPowerInputDivergenceEvidence,
    PeerPinFunctionEvidence,
    PeerUnconnectedPinEvidence,
    PowerInputPeerCandidate,
    UnconnectedPeerPinCandidate,
    generic_peer_pin_assignment_outlier_candidate,
    generic_power_input_assignment_divergence_candidate,
)


def source_from_generic_peer_outlier(
    source: PeerPinAssignmentOutlier,
) -> GenericPeerPinAssignmentOutlierSource:
    """Retain native peer identity, assignments, majority and anchor facts."""
    if source.majority_net is None:
        raise ValueError("Generic peer assignment sources require a selected majority")
    if any(len(nets) != 1 for nets in source.assignments.values()):
        raise ValueError("Generic peer assignment sources require one assigned net per peer")
    return GenericPeerPinAssignmentOutlierSource(
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        components=tuple(
            ComponentPeerPinIdentitySource(
                reference=component.reference,
                symbol=component.symbol,
                part_id=component.part_id,
                value=component.value,
                footprint=component.footprint,
            )
            for component in source.peer_components
        ),
        pin_number=source.pin_number,
        pin_function=source.pin_function,
        electrical_type=source.electrical_type,
        assignments=tuple(
            ComponentPeerPinAssignmentSource(pin=pin, net=nets[0])
            for pin, nets in source.assignments.items()
        ),
        shared_anchors=tuple(
            ComponentPeerPinAnchorSource(pins=anchor.pins, net=anchor.net)
            for anchor in source.shared_anchors
        ),
        majority_net=source.majority_net,
        outlier_pins=source.outlier_pins,
    )


def generic_peer_outlier_from_source(
    source: GenericPeerPinAssignmentOutlierSource,
) -> PeerPinAssignmentOutlier:
    """Restore the scan record used by the shared candidate renderer."""
    return PeerPinAssignmentOutlier(
        symbol=source.peer_symbols[0],
        pin_number=source.pin_number,
        electrical_type=source.electrical_type,
        assignments={item.pin: (item.net,) for item in source.assignments},
        pin_function=source.pin_function,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        peer_components=tuple(
            PeerPinComponentIdentity(
                reference=item.reference,
                symbol=item.symbol,
                part_id=item.part_id,
                value=item.value,
                footprint=item.footprint,
            )
            for item in source.components
        ),
        shared_anchor_contacts=source.shared_anchor_contacts,
        shared_anchors=tuple(
            PeerPinSharedAnchor(pins=item.pins, net=item.net) for item in source.shared_anchors
        ),
        majority_net=source.majority_net,
        outlier_pins=source.outlier_pins,
    )


def generic_peer_candidate_from_source(
    source: GenericPeerPinAssignmentOutlierSource,
) -> GenericPeerPinCandidate:
    """Rebuild the live candidate from a retained report source row."""
    return generic_peer_pin_assignment_outlier_candidate(generic_peer_outlier_from_source(source))


def source_from_generic_power_input_divergence(
    source: GenericPowerInputDivergenceEvidence,
) -> GenericPowerInputDivergenceSource:
    """Retain peer identity, exact assignments, and per-pin function observations."""
    outlier = source.outlier
    if outlier.peer_identity_basis != "exact_symbol":
        raise ValueError("Generic power-input source rows require exact-symbol peers")
    if any(len(nets) != 1 for nets in outlier.assignments.values()):
        raise ValueError("Generic power-input sources require one assigned net per peer")
    functions_by_pin = {item.pin.casefold(): item.function for item in source.pin_functions}
    return GenericPowerInputDivergenceSource(
        peer_identity_basis=outlier.peer_identity_basis,
        peer_identity=outlier.peer_identity,
        peer_symbols=outlier.peer_symbols,
        components=tuple(
            ComponentPeerPowerInputIdentitySource(
                reference=pin.rpartition(".")[0],
                symbol=outlier.symbol,
            )
            for pin in outlier.assignments
        ),
        pin_number=outlier.pin_number,
        assignments=tuple(
            ComponentPeerPowerInputAssignmentSource(
                pin=pin,
                net=nets[0],
                function=functions_by_pin.get(pin.casefold()),
            )
            for pin, nets in outlier.assignments.items()
        ),
    )


def generic_power_input_divergence_from_source(
    source: GenericPowerInputDivergenceSource,
) -> GenericPowerInputDivergenceEvidence:
    """Restore the typed scan record used by the shared candidate renderer."""
    outlier = PeerPinAssignmentOutlier(
        symbol=source.peer_identity,
        pin_number=source.pin_number,
        electrical_type="power_in",
        assignments={item.pin: (item.net,) for item in source.assignments},
        pin_function=source.assignments[0].function,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        peer_components=(),
    )
    return GenericPowerInputDivergenceEvidence(
        outlier=outlier,
        pin_functions=tuple(
            PeerPinFunctionEvidence(pin=item.pin, function=item.function)
            for item in source.assignments
        ),
    )


def generic_power_input_divergence_candidate_from_source(
    source: GenericPowerInputDivergenceSource,
) -> PowerInputPeerCandidate:
    """Rebuild the live review prompt from its retained report source row."""
    return generic_power_input_assignment_divergence_candidate(
        generic_power_input_divergence_from_source(source)
    )


def source_from_unconnected_peer_evidence(
    source: PeerUnconnectedPinEvidence,
) -> ComponentPeerUnconnectedPinSource:
    """Retain every native peer observation used by an unconnected-pin prompt."""
    outlier = source.outlier
    if not outlier.peer_components:
        raise ValueError("Unconnected peer sources require exact component identities")
    return ComponentPeerUnconnectedPinSource(
        kind=source.kind,
        peer_identity_basis=outlier.peer_identity_basis,
        peer_identity=outlier.peer_identity,
        peer_symbols=outlier.peer_symbols,
        components=tuple(
            ComponentPeerPinIdentitySource(
                reference=item.reference,
                symbol=item.symbol,
                part_id=item.part_id,
                value=item.value,
                footprint=item.footprint,
            )
            for item in outlier.peer_components
        ),
        pin_number=outlier.pin_number,
        pin_function=outlier.pin_function,
        electrical_type=outlier.electrical_type,
        assignments=tuple(
            ComponentPeerPinObservedAssignmentSource(pin=pin, nets=nets)
            for pin, nets in outlier.assignments.items()
        ),
        shared_anchors=tuple(
            ComponentPeerPinAnchorSource(pins=item.pins, net=item.net)
            for item in outlier.shared_anchors
        ),
        majority_net=outlier.majority_net,
        outlier_pins=outlier.outlier_pins,
    )


def unconnected_peer_evidence_from_source(
    source: ComponentPeerUnconnectedPinSource,
) -> PeerUnconnectedPinEvidence:
    """Restore the typed scan observation used by the live candidate renderer."""
    outlier = PeerPinAssignmentOutlier(
        symbol=source.peer_symbols[0],
        pin_number=source.pin_number,
        electrical_type=source.electrical_type,
        assignments={item.pin: item.nets for item in source.assignments},
        pin_function=source.pin_function,
        peer_identity_basis=source.peer_identity_basis,
        peer_identity=source.peer_identity,
        peer_symbols=source.peer_symbols,
        peer_components=tuple(
            PeerPinComponentIdentity(
                reference=item.reference,
                symbol=item.symbol,
                part_id=item.part_id,
                value=item.value,
                footprint=item.footprint,
            )
            for item in source.components
        ),
        shared_anchor_contacts=source.shared_anchor_contacts,
        shared_anchors=tuple(
            PeerPinSharedAnchor(pins=item.pins, net=item.net) for item in source.shared_anchors
        ),
        majority_net=source.majority_net,
        outlier_pins=source.outlier_pins,
    )
    return PeerUnconnectedPinEvidence(kind=source.kind, outlier=outlier)


def unconnected_peer_pin_candidate_from_evidence(
    source: PeerUnconnectedPinEvidence,
) -> UnconnectedPeerPinCandidate:
    """Build the canonical live or restored candidate for one open peer pin."""
    group = source.outlier
    identity = component_peer_pin_identity_context(group)
    match source.kind:
        case "power_output":
            subject = (
                f"{identity.subject_identity} pin {group.pin_number}: fitted peer power-output "
                "assignment is missing"
            )
            message = (
                f"Fitted components with {identity.identity_description} have an unassigned pin that "
                "KiCad classifies as power_out, while at least one fitted peer's matching pin "
                "has a net assignment. Review whether the open output is intentionally unused "
                f"or its connection is missing; {identity.independent_net_note}."
            )
        case "signal_output":
            subject = (
                f"{identity.subject_identity} pin {group.pin_number}: fitted peer signal-output "
                "assignment is missing"
            )
            message = (
                f"Fitted components with {identity.identity_description} have an unassigned pin that "
                "KiCad classifies as output, while at least one fitted peer's matching pin "
                "has a net assignment. Review whether the open output is intentionally unused "
                f"or its connection is missing; {identity.independent_net_note}."
            )
        case "signal_input":
            subject = (
                f"{identity.subject_identity} pin {group.pin_number}: fitted peer signal-input "
                "assignment is missing"
            )
            message = (
                f"Fitted components with {identity.identity_description} have an unassigned pin that "
                f"KiCad classifies as {group.electrical_type}, while at least one fitted "
                "peer's matching pin has a net assignment. Review whether the open input is "
                f"intentionally unused or its signal connection is missing; "
                f"{identity.independent_net_note}."
            )
        case "bidirectional":
            subject = (
                f"{identity.subject_identity} pin {group.pin_number}: fitted peer bidirectional-pin "
                "assignment is missing"
            )
            message = (
                f"Fitted components with {identity.identity_description} have an unassigned pin that "
                "KiCad classifies as bidirectional, while at least one fitted peer's matching "
                "pin has a net assignment. Review whether the open pin is intentionally "
                f"unused or its connection is missing; {identity.independent_net_note}."
            )
        case _ as unreachable:
            assert_never(unreachable)
    return UnconnectedPeerPinCandidate.from_source_evidence(
        source,
        subject=subject,
        message=message,
    )


def unconnected_peer_pin_candidate_from_source(
    source: ComponentPeerUnconnectedPinSource,
) -> UnconnectedPeerPinCandidate:
    """Replay a saved unconnected-peer row through the canonical candidate builder."""
    return unconnected_peer_pin_candidate_from_evidence(
        unconnected_peer_evidence_from_source(source)
    )

"""Capture and replay generic component-peer open-pin source rows."""

from __future__ import annotations

from .component_peer_pin_open_report_models import (
    ComponentPeerOpenAnchorSource,
    ComponentPeerOpenAssignmentSource,
    ComponentPeerOpenReportSource,
)
from .component_peer_pin_scan import PeerPinAssignmentOutlier
from .component_peer_pin_source_models import ComponentPeerPinIdentitySource
from .component_peer_pin_source_types import PeerPinComponentIdentity, PeerPinSharedAnchor
from .design_lint_component_peer_open_candidate_evidence import (
    GenericComponentPeerOpenCandidate,
    generic_component_peer_open_prompt_fields,
    project_generic_component_peer_open_outlier,
)
from .design_lint_types import Candidate
from .netlist_pin_assignments import netlist_pin_function_index


def generic_component_peer_open_source_from_candidate(
    candidate: GenericComponentPeerOpenCandidate,
) -> ComponentPeerOpenReportSource:
    """Retain native component identities, per-peer functions, assignments, and anchors."""
    source = candidate.source_evidence
    outlier = source.outlier
    functions = netlist_pin_function_index(source.scan_evidence.observed)
    return ComponentPeerOpenReportSource(
        rule_id=source.scan_evidence.rule_id,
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
        electrical_type=outlier.electrical_type,
        assignments=tuple(
            ComponentPeerOpenAssignmentSource(
                pin=pin,
                nets=nets,
                function=functions.get(pin.casefold()),
            )
            for pin, nets in outlier.assignments.items()
        ),
        shared_anchors=tuple(
            ComponentPeerOpenAnchorSource(pins=item.pins, net=item.net)
            for item in outlier.shared_anchors
        ),
    )


def generic_component_peer_open_outlier_from_source(
    source: ComponentPeerOpenReportSource,
) -> PeerPinAssignmentOutlier:
    """Restore the native peer outlier used by shared live prompt renderers."""
    return PeerPinAssignmentOutlier(
        symbol=(
            source.peer_identity
            if source.peer_identity_basis == "exact_symbol"
            else source.peer_symbols[0]
        ),
        pin_number=source.pin_number,
        electrical_type=source.electrical_type,
        assignments={item.pin: item.nets for item in source.assignments},
        pin_function=source.assignments[0].function,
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
    )


def generic_component_peer_open_candidate_from_source(
    source: ComponentPeerOpenReportSource,
) -> Candidate:
    """Rebuild the canonical subject, message, and evidence from one retained source row."""
    outlier = generic_component_peer_open_outlier_from_source(source)
    subject, message = generic_component_peer_open_prompt_fields(source.rule_id, outlier)
    projection = project_generic_component_peer_open_outlier(source.rule_id, outlier)
    return Candidate(
        rule_id=projection.rule_id,
        subject=subject,
        message=message,
        evidence=projection.evidence,
    )

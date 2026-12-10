"""Capture and replay named component power-input peer source rows."""

from __future__ import annotations

from .component_named_power_input_candidates import (
    named_power_input_peer_candidate,
)
from .component_named_power_input_report_models import (
    NamedPowerInputAssignmentSource,
    NamedPowerInputPeerSource,
)
from .component_peer_pin_scan import PeerPinAssignmentOutlier
from .component_peer_pin_source_models import ComponentPeerPinIdentitySource
from .component_peer_pin_source_types import PeerPinComponentIdentity
from .design_lint_component_peer_candidate_evidence import (
    NamedPowerInputAllOpenEvidence,
    NamedPowerInputDivergenceEvidence,
    NamedPowerInputOpenEvidence,
    PeerPinFunctionEvidence,
    PowerInputPeerCandidate,
)


def named_power_input_source_from_candidate(
    candidate: PowerInputPeerCandidate,
) -> NamedPowerInputPeerSource:
    """Retain exact peer identities, functions, and zero-or-one net assignments."""
    source = candidate.source_evidence
    match source:
        case NamedPowerInputDivergenceEvidence():
            rule_id = "component.peer_power_input_named_assignment_divergence"
        case NamedPowerInputOpenEvidence():
            rule_id = "component.peer_power_input_open_assignment"
        case NamedPowerInputAllOpenEvidence():
            rule_id = "component.peer_power_input_named_all_open"
        case _:
            raise ValueError("Named power-input source capture requires a named peer candidate")
    outlier = source.outlier
    if not outlier.peer_components:
        raise ValueError("Named power-input sources require exact component identity rows")
    if outlier.electrical_type != "power_in":
        raise ValueError("Named power-input sources require the native power_in type")
    functions_by_pin = {item.pin.casefold(): item.function for item in source.pin_functions}
    assignment_sources: list[NamedPowerInputAssignmentSource] = []
    for pin, nets in outlier.assignments.items():
        function = functions_by_pin.get(pin.casefold())
        if function is None:
            raise ValueError("Named power-input sources require each native pin function")
        assignment_sources.append(
            NamedPowerInputAssignmentSource(pin=pin, nets=nets, function=function)
        )
    return NamedPowerInputPeerSource(
        rule_id=rule_id,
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
        electrical_type=outlier.electrical_type,
        pin_number=outlier.pin_number,
        assignments=tuple(assignment_sources),
    )


def named_power_input_candidate_from_source(
    source: NamedPowerInputPeerSource,
) -> PowerInputPeerCandidate:
    """Restore a typed named-peer observation through its canonical renderer."""
    outlier = PeerPinAssignmentOutlier(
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
    )
    pin_functions = tuple(
        PeerPinFunctionEvidence(pin=item.pin, function=item.function) for item in source.assignments
    )
    match source.rule_id:
        case "component.peer_power_input_named_assignment_divergence":
            evidence = NamedPowerInputDivergenceEvidence(
                outlier=outlier,
                pin_functions=pin_functions,
            )
        case "component.peer_power_input_open_assignment":
            evidence = NamedPowerInputOpenEvidence(
                outlier=outlier,
                pin_functions=pin_functions,
            )
        case "component.peer_power_input_named_all_open":
            evidence = NamedPowerInputAllOpenEvidence(
                outlier=outlier,
                pin_functions=pin_functions,
            )
    return named_power_input_peer_candidate(evidence)

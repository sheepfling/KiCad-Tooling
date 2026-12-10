"""Evaluate IPC-D-356 contacts against attributed X2 copper and drill spans."""

from __future__ import annotations

from .pcb_gerber_x2_drill_bindings import unique_plated_drill_hit
from .pcb_gerber_x2_excellon import PlatedDrillEvidence
from .pcb_gerber_x2_ipc356 import Ipc356Contact
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_gerber_x2_topology_findings import make_topology_finding
from .pcb_gerber_x2_topology_graph import (
    CopperConnectivityGraph,
    make_contact_point,
)
from .pcb_gerber_x2_topology_models import PcbGerberX2TopologyFinding
from .pcb_gerber_x2_via_spans import (
    CONTACT_TOLERANCE_MM,
    native_via_drill_index,
    resolve_native_via_span,
)


def contact_label(contact: Ipc356Contact) -> str:
    if contact.pad is not None:
        return contact.pad
    return f"via@{contact.x_mm:.3f},{contact.y_mm:.3f}mm"


def _drill_index_for_contact(
    contact: Ipc356Contact,
    drills: tuple[PlatedDrillEvidence, ...],
    authorization: PcbGerberX2NetTieAuthorization,
    claimed: set[tuple[int, int]],
) -> tuple[int, int] | None:
    if contact.is_via:
        span = resolve_native_via_span(contact, authorization, set())
        return native_via_drill_index(span.observation, drills, authorization, claimed)
    expected_function = ("Plated", "1", str(len(authorization.copper_layers)), "PTH")
    return unique_plated_drill_hit(
        contact.x_mm,
        contact.y_mm,
        expected_function,
        drills,
        claimed,
        ambiguous_message="IPC-D-356 plated contact has ambiguous drill assignment",
    )


def _parts_at_layers(
    graph: CopperConnectivityGraph,
    contact: Ipc356Contact,
    layer_indexes: tuple[int, ...],
) -> tuple[int, ...]:
    point = make_contact_point(contact.x_mm, contact.y_mm)
    return tuple(
        index
        for layer_index in layer_indexes
        for index in graph.parts_at(layer_index, point, CONTACT_TOLERANCE_MM)
    )


def _pad_parts_for_contact(
    graph: CopperConnectivityGraph,
    contact: Ipc356Contact,
) -> tuple[int, ...]:
    assert contact.pad is not None
    point = make_contact_point(contact.x_mm, contact.y_mm)
    return tuple(
        index
        for index in graph.parts_for_pad(contact.pad)
        if graph.parts[index].geometry.distance(point) <= CONTACT_TOLERANCE_MM
    )


def _plated_parts(
    graph: CopperConnectivityGraph,
    contact: Ipc356Contact,
    authorization: PcbGerberX2NetTieAuthorization,
    claimed_vias: set[str],
) -> tuple[int, ...]:
    if contact.is_via:
        span = resolve_native_via_span(contact, authorization, claimed_vias)
        return _parts_at_layers(graph, contact, span.layer_indexes)
    return _parts_at_layers(graph, contact, tuple(range(len(graph.layers))))


def add_contact_findings_and_connections(
    graph: CopperConnectivityGraph,
    contacts: tuple[Ipc356Contact, ...],
    drills: tuple[PlatedDrillEvidence, ...],
    authorization: PcbGerberX2NetTieAuthorization,
    source_evidence: tuple[str, ...],
) -> tuple[tuple[PcbGerberX2TopologyFinding, ...], dict[str, set[int]]]:
    """Match contacts, bind via spans, and join only physically plated layers."""
    findings: list[PcbGerberX2TopologyFinding] = []
    net_parts: dict[str, set[int]] = {}
    claimed_drills: set[tuple[int, int]] = set()
    claimed_vias: set[str] = set()

    for contact in contacts:
        label = contact_label(contact)
        if contact.is_via:
            span = resolve_native_via_span(contact, authorization, claimed_vias)
            layer_indexes = span.layer_indexes
            if (
                span.observation.net is not None
                and span.observation.net.casefold() != contact.net.casefold()
            ):
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.contact_net_mismatch",
                        f"IPC-D-356 via {label} and native PCB assign different nets",
                        nets=(contact.net, span.observation.net),
                        layers=tuple(authorization.copper_layers[index] for index in layer_indexes),
                        contacts=(label,),
                        evidence=source_evidence,
                    )
                )
        else:
            layer_indexes = tuple(range(len(graph.layers)))

        if contact.pad is None:
            candidates = _parts_at_layers(graph, contact, layer_indexes)
            via_pads = tuple(
                index
                for index in candidates
                if (aperture_function := graph.parts[index].feature.aperture_function) is not None
                and aperture_function.casefold().startswith("viapad")
            )
            if not via_pads:
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.contact_missing_copper",
                        f"IPC-D-356 via {label} has no attributed X2 via pad on its native span",
                        nets=(contact.net,),
                        contacts=(label,),
                        evidence=source_evidence,
                    )
                )
        else:
            pad_candidates = graph.parts_for_pad(contact.pad)
            candidates = _pad_parts_for_contact(graph, contact)
            if not candidates:
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.contact_missing_copper",
                        f"IPC-D-356 pad {label} has no matching X2 copper at its coordinate",
                        nets=(contact.net,),
                        contacts=(label,),
                        evidence=(
                            *source_evidence,
                            *(
                                graph.layers[graph.parts[index].layer_index].artifact.sha256
                                for index in pad_candidates
                            ),
                        ),
                    )
                )

        wrong_net = tuple(
            index
            for index in candidates
            if graph.parts[index].feature.net.casefold() != contact.net.casefold()
        )
        if wrong_net:
            findings.append(
                make_topology_finding(
                    "pcb.export_connectivity.contact_net_mismatch",
                    f"IPC-D-356 contact {label} and X2 copper assign different nets",
                    nets=(contact.net, *(graph.parts[index].feature.net for index in wrong_net)),
                    layers=tuple(graph.parts[index].layer for index in wrong_net),
                    contacts=(label,),
                    evidence=source_evidence,
                )
            )
        matching = tuple(
            index
            for index in candidates
            if graph.parts[index].feature.net.casefold() == contact.net.casefold()
        )
        net_key = contact.net.casefold()
        if matching:
            net_parts.setdefault(net_key, set()).update(matching)

        if contact.has_plated_barrel:
            drill_index = _drill_index_for_contact(
                contact,
                drills,
                authorization,
                claimed_drills,
            )
            if drill_index is None:
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.via_drill_missing",
                        f"IPC-D-356 plated contact {label} has no matching plated drill hit",
                        nets=(contact.net,),
                        contacts=(label,),
                        evidence=source_evidence,
                    )
                )
                continue
            barrel_parts = _plated_parts(graph, contact, authorization, set())
            barrel_wrong_net = tuple(
                index
                for index in barrel_parts
                if graph.parts[index].feature.net.casefold() != contact.net.casefold()
            )
            if barrel_wrong_net:
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.contact_net_mismatch",
                        f"Plated contact {label} overlaps copper assigned to another net",
                        nets=(
                            contact.net,
                            *(graph.parts[index].feature.net for index in barrel_wrong_net),
                        ),
                        layers=tuple(graph.parts[index].layer for index in barrel_wrong_net),
                        contacts=(label,),
                        evidence=source_evidence,
                    )
                )
            if barrel_parts:
                graph.connect_same_net(barrel_parts)
                net_parts.setdefault(net_key, set()).update(
                    index
                    for index in barrel_parts
                    if graph.parts[index].feature.net.casefold() == net_key
                )

    return tuple(findings), net_parts


def via_short_findings(
    graph: CopperConnectivityGraph,
    contacts: tuple[Ipc356Contact, ...],
    drills: tuple[PlatedDrillEvidence, ...],
    authorization: PcbGerberX2NetTieAuthorization,
    source_evidence: tuple[str, ...],
) -> tuple[PcbGerberX2TopologyFinding, ...]:
    """Report distinct nets touched by one source-bound plated transition."""
    findings: list[PcbGerberX2TopologyFinding] = []
    claimed_drills: set[tuple[int, int]] = set()
    claimed_vias: set[str] = set()
    for contact in contacts:
        if not contact.has_plated_barrel:
            continue
        if _drill_index_for_contact(contact, drills, authorization, claimed_drills) is None:
            continue
        parts = _plated_parts(graph, contact, authorization, claimed_vias)
        nets: dict[str, str] = {}
        for index in parts:
            name = graph.parts[index].feature.net
            nets.setdefault(name.casefold(), name)
        if len(nets) > 1:
            label = contact_label(contact)
            findings.append(
                make_topology_finding(
                    "pcb.export_connectivity.short",
                    f"Plated contact {label} joins distinct nets within its evidenced span",
                    nets=tuple(nets.values()),
                    layers=tuple(graph.parts[index].layer for index in parts),
                    contacts=(label,),
                    evidence=source_evidence,
                )
            )
    return tuple(findings)


def open_contact_net_findings(
    graph: CopperConnectivityGraph,
    contacts: tuple[Ipc356Contact, ...],
    net_parts: dict[str, set[int]],
    evidence: tuple[str, ...],
) -> tuple[PcbGerberX2TopologyFinding, ...]:
    """Report same-net D356 contacts spanning disconnected exported copper."""
    contact_names: dict[str, set[str]] = {}
    contact_net_names: dict[str, str] = {}
    for contact in contacts:
        key = contact.net.casefold()
        contact_names.setdefault(key, set()).add(contact_label(contact))
        contact_net_names.setdefault(key, contact.net)
    findings: list[PcbGerberX2TopologyFinding] = []
    for net_key, indexes in net_parts.items():
        roots = {graph.root(index) for index in indexes}
        if len(roots) <= 1:
            continue
        root_indexes = tuple(index for index in indexes if graph.root(index) in roots)
        findings.append(
            make_topology_finding(
                "pcb.export_connectivity.open",
                f"IPC-D-356 contacts on {contact_net_names[net_key]} span disconnected exported copper",
                nets=(contact_net_names[net_key],),
                layers=tuple(graph.parts[index].layer for index in root_indexes),
                contacts=tuple(contact_names.get(net_key, ())),
                evidence=evidence,
            )
        )
    return tuple(findings)

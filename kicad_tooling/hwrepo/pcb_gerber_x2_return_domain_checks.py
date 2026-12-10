"""Compare exported copper with explicitly authored return-domain requirements."""

from __future__ import annotations

from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_ipc356 import Ipc356Contact
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_gerber_x2_topology_findings import make_topology_finding
from .pcb_gerber_x2_topology_graph import CopperConnectivityGraph
from .pcb_gerber_x2_topology_models import PcbGerberX2TopologyFinding


def _root(parent: dict[int, int], item: int) -> int:
    while parent[item] != item:
        parent[item] = parent[parent[item]]
        item = parent[item]
    return item


def _join(parent: dict[int, int], left: int, right: int) -> None:
    left_root, right_root = _root(parent, left), _root(parent, right)
    if left_root != right_root:
        parent[max(left_root, right_root)] = min(left_root, right_root)


def _connect_authorized_tie_features(
    graph: CopperConnectivityGraph,
    authorization: PcbGerberX2NetTieAuthorization,
    authorized_feature_links: tuple[tuple[str, str], ...],
) -> dict[int, int]:
    roots = {graph.root(index) for index in range(len(graph.parts))}
    parent = {item: item for item in roots}
    authorized_pairs = {
        frozenset(pad.casefold() for pad in pair) for pair in authorization.authorized_pad_pairs
    }
    pad_by_feature = {
        part.feature.feature_id: part.feature.pad
        for part in graph.parts
        if part.feature.pad is not None
    }
    for left_feature, right_feature in authorized_feature_links:
        left_pad = pad_by_feature.get(left_feature)
        right_pad = pad_by_feature.get(right_feature)
        if (
            left_pad is None
            or right_pad is None
            or frozenset((left_pad.casefold(), right_pad.casefold())) not in authorized_pairs
        ):
            raise IncompleteGerberEvidence(
                "Authorized return-bond feature evidence lost its exact pad identity"
            )
        left_parts = graph.parts_for_feature(left_feature)
        right_parts = graph.parts_for_feature(right_feature)
        for left in left_parts:
            for right in right_parts:
                _join(parent, graph.root(left), graph.root(right))
    return parent


def evaluate_exported_return_domains(
    authorization: PcbGerberX2NetTieAuthorization,
    contacts: tuple[Ipc356Contact, ...],
    graph: CopperConnectivityGraph,
    authorized_feature_links: tuple[tuple[str, str], ...],
    source_evidence: tuple[str, ...],
) -> tuple[PcbGerberX2TopologyFinding, ...]:
    """Check direct/bonded return requirements against exact exported contacts."""
    if not authorization.return_domains:
        return ()
    contacts_by_pad: dict[str, Ipc356Contact] = {}
    for contact in contacts:
        if contact.pad is None:
            continue
        key = contact.pad.casefold()
        if key in contacts_by_pad:
            raise IncompleteGerberEvidence("IPC-D-356 contains ambiguous exact pad contacts")
        contacts_by_pad[key] = contact

    parent = _connect_authorized_tie_features(graph, authorization, authorized_feature_links)
    findings: list[PcbGerberX2TopologyFinding] = []
    for domain in authorization.return_domains:
        endpoint_roots: list[int] = []
        observed_nets: list[str] = []
        observed_layers: list[str] = []
        complete_contacts = True
        for endpoint in domain.endpoints:
            contact = contacts_by_pad.get(endpoint.pad.casefold())
            if contact is None:
                complete_contacts = False
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.return_endpoint_missing",
                        f"Required return endpoint {endpoint.pad} is absent from exported IPC-D-356",
                        nets=(endpoint.net,),
                        layers=(),
                        contacts=(endpoint.pad,),
                        evidence=source_evidence,
                    )
                )
                continue
            observed_nets.append(contact.net)
            if contact.net.casefold() != endpoint.net.casefold():
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.return_endpoint_net_mismatch",
                        f"Return endpoint {endpoint.pad} is exported on {contact.net}; "
                        f"the authored requirement expects {endpoint.net}",
                        nets=(endpoint.net, contact.net),
                        layers=(),
                        contacts=(endpoint.pad,),
                        evidence=source_evidence,
                    )
                )
            parts = graph.parts_for_pad(endpoint.pad)
            if not parts:
                complete_contacts = False
                continue
            endpoint_roots.extend(graph.root(index) for index in parts)
            observed_layers.extend(graph.parts[index].layer for index in parts)

        connected_roots = {_root(parent, item) for item in endpoint_roots}
        if (
            not complete_contacts
            or len(endpoint_roots)
            != sum(len(graph.parts_for_pad(item.pad)) for item in domain.endpoints)
            or len(connected_roots) != 1
        ):
            findings.append(
                make_topology_finding(
                    "pcb.export_connectivity.return_domain_open",
                    f"Authored {domain.topology} return domain {domain.id} is not continuously "
                    "connected in exported copper",
                    nets=tuple(observed_nets)
                    or tuple(endpoint.net for endpoint in domain.endpoints),
                    layers=tuple(observed_layers),
                    contacts=tuple(endpoint.pad for endpoint in domain.endpoints),
                    evidence=source_evidence,
                )
            )
    return tuple(findings)

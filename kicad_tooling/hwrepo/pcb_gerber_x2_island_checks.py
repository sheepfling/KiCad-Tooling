"""Review exported copper components not reached by any D356 contact."""

from __future__ import annotations

from collections import defaultdict

from .pcb_gerber_x2_ipc356 import Ipc356Contact
from .pcb_gerber_x2_topology_findings import make_topology_finding
from .pcb_gerber_x2_topology_graph import CopperConnectivityGraph
from .pcb_gerber_x2_topology_models import PcbGerberX2TopologyFinding

MAX_FEATURE_IDENTITIES_PER_FINDING = 25


def uncontacted_copper_findings(
    graph: CopperConnectivityGraph,
    contacts: tuple[Ipc356Contact, ...],
    contact_net_parts: dict[str, set[int]],
    evidence: tuple[str, ...],
) -> tuple[PcbGerberX2TopologyFinding, ...]:
    """Flag attributed components on contacted nets that no D356 contact reaches.

    This is a REVIEW heuristic. The topology graph joins cross-layer copper only
    where source-bound native via or through-hole pad evidence matches a plated
    drill and X2 copper span, or a D356 contact establishes that barrel. An
    uncontacted component may still connect through another unmodeled path.
    """
    contact_net_names: dict[str, str] = {}
    for contact in contacts:
        contact_net_names.setdefault(contact.net.casefold(), contact.net)

    anchored_roots = {
        net: {graph.root(index) for index in indexes} for net, indexes in contact_net_parts.items()
    }
    uncontacted: dict[str, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
    for index, part in enumerate(graph.parts):
        net_key = part.feature.net.casefold()
        net_anchors = anchored_roots.get(net_key)
        if net_key not in contact_net_names or not net_anchors:
            continue
        root = graph.root(index)
        if root not in net_anchors:
            uncontacted[net_key][root].append(index)

    findings: list[PcbGerberX2TopologyFinding] = []
    for net_key in sorted(uncontacted):
        components = uncontacted[net_key]
        indexes = tuple(index for members in components.values() for index in members)
        feature_ids = tuple(
            f"{graph.parts[index].layer}:{graph.parts[index].feature.feature_id}"
            + (
                f"({graph.parts[index].feature.pad})"
                if graph.parts[index].feature.pad is not None
                else ""
            )
            for index in sorted(
                indexes,
                key=lambda item: (
                    graph.parts[item].layer.casefold(),
                    graph.parts[item].feature.feature_id,
                    (graph.parts[item].feature.pad or "").casefold(),
                ),
            )
        )
        examples_text = ", ".join(feature_ids[:MAX_FEATURE_IDENTITIES_PER_FINDING])
        remainder = len(feature_ids) - MAX_FEATURE_IDENTITIES_PER_FINDING
        if remainder > 0:
            examples_text += f", plus {remainder} more"
        summary = (
            f"{len(components)} exported copper component(s) on "
            f"{contact_net_names[net_key]} are not reached by IPC-D-356 contacts "
            "through the modeled plated spans; inspect for an isolated island, "
            "intentional uncontacted copper, or a cross-layer path absent from D356; "
            f"example X2 features: {examples_text}"
        )
        findings.append(
            make_topology_finding(
                "pcb.export_connectivity.uncontacted_copper",
                summary,
                nets=(contact_net_names[net_key],),
                layers=tuple(graph.parts[index].layer for index in indexes),
                evidence=evidence,
            )
        )
    return tuple(findings)


def no_d356_contact_copper_findings(
    graph: CopperConnectivityGraph,
    contacts: tuple[Ipc356Contact, ...],
    contact_findings: tuple[PcbGerberX2TopologyFinding, ...],
    evidence: tuple[str, ...],
) -> tuple[PcbGerberX2TopologyFinding, ...]:
    """Review attributed copper nets absent from the complete D356 contact inventory.

    This opt-in heuristic reports an evidence gap. It does not establish that a
    no-contact copper net is electrically wrong. A more specific D356-to-copper
    net mismatch takes precedence to avoid duplicating its diagnosis.
    """
    contact_net_keys = {contact.net.casefold() for contact in contacts}
    mismatched_net_keys = {
        net.casefold()
        for finding in contact_findings
        if finding.code == "pcb.export_connectivity.contact_net_mismatch"
        for net in finding.nets
    }
    net_names: dict[str, str] = {}
    net_parts: dict[str, list[int]] = defaultdict(list)
    for index, part in enumerate(graph.parts):
        net = part.feature.net
        net_key = net.casefold()
        if not net or net_key in contact_net_keys or net_key in mismatched_net_keys:
            continue
        net_names.setdefault(net_key, net)
        net_parts[net_key].append(index)

    findings: list[PcbGerberX2TopologyFinding] = []
    for net_key in sorted(net_parts):
        indexes = net_parts[net_key]
        components = {graph.root(index) for index in indexes}
        feature_ids = tuple(
            f"{graph.parts[index].layer}:{graph.parts[index].feature.feature_id}"
            + (
                f"({graph.parts[index].feature.pad})"
                if graph.parts[index].feature.pad is not None
                else ""
            )
            for index in sorted(
                indexes,
                key=lambda item: (
                    graph.parts[item].layer.casefold(),
                    graph.parts[item].feature.feature_id,
                    (graph.parts[item].feature.pad or "").casefold(),
                ),
            )
        )
        examples_text = ", ".join(feature_ids[:MAX_FEATURE_IDENTITIES_PER_FINDING])
        remainder = len(feature_ids) - MAX_FEATURE_IDENTITIES_PER_FINDING
        if remainder > 0:
            examples_text += f", plus {remainder} more"
        name = net_names[net_key]
        component_word = "component" if len(components) == 1 else "components"
        findings.append(
            make_topology_finding(
                "pcb.export_connectivity.no_d356_contact",
                f"{len(components)} exported copper {component_word} on {name} have no "
                "IPC-D-356 contact record; review whether the copper is intentional, "
                f"unused, or missing contact evidence; example X2 features: {examples_text}",
                nets=(name,),
                layers=tuple(graph.parts[index].layer for index in indexes),
                evidence=evidence,
            )
        )
    return tuple(findings)

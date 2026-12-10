"""Compare authored pin relationships with native PCB and IPC-D-356 endpoints."""

from __future__ import annotations

from .pcb_gerber_x2_errors import IncompleteGerberEvidence
from .pcb_gerber_x2_ipc356 import Ipc356Contact
from .pcb_gerber_x2_models import PcbGerberX2NetTieAuthorization
from .pcb_gerber_x2_topology_findings import make_topology_finding
from .pcb_gerber_x2_topology_models import PcbGerberX2TopologyFinding
from .pcb_return_path_models import PcbReturnDomainRequirement
from .pin_connectivity_models import PinRelationshipRule


def _covered_by_direct_return(
    rule: PinRelationshipRule,
    domains: tuple[PcbReturnDomainRequirement, ...],
    *,
    return_domains_active: bool,
) -> bool:
    if not return_domains_active or rule.topology != "common_net":
        return False
    pins = {item.casefold() for item in rule.pins}
    for domain in domains:
        if domain.topology != "direct":
            continue
        domain_pins = {item.pad.casefold() for item in domain.endpoints}
        if pins <= domain_pins and (
            rule.net is None
            or all(item.net.casefold() == rule.net.casefold() for item in domain.endpoints)
        ):
            return True
    return False


def evaluate_exported_pin_relationships(
    authorization: PcbGerberX2NetTieAuthorization,
    contacts: tuple[Ipc356Contact, ...],
    source_evidence: tuple[str, ...],
    *,
    unconnected_pads: tuple[str, ...] = (),
    return_domains_active: bool = False,
) -> tuple[PcbGerberX2TopologyFinding, ...]:
    """Check authored pin assignments at native board and fabrication boundaries.

    Copper continuity remains owned by ``pcb.export_copper_open`` and explicit
    return domains remain owned by ``pcb.export_return_domain``.
    """
    if not authorization.pin_relationships:
        return ()

    pads_by_id = {item.pad.casefold(): item for item in authorization.native_pads}
    contacts_by_id: dict[str, Ipc356Contact] = {}
    unconnected_pad_ids = {pad.casefold() for pad in unconnected_pads}
    required_pins = {
        pin.casefold()
        for rule in authorization.pin_relationships
        if not _covered_by_direct_return(
            rule,
            authorization.return_domains,
            return_domains_active=return_domains_active,
        )
        for pin in rule.pins
    }
    for contact in contacts:
        if contact.pad is None or contact.pad.casefold() not in required_pins:
            continue
        key = contact.pad.casefold()
        if key in contacts_by_id:
            raise IncompleteGerberEvidence(
                "IPC-D-356 contains ambiguous exact contacts for an authored pin relationship"
            )
        contacts_by_id[key] = contact

    findings: list[PcbGerberX2TopologyFinding] = []
    for rule in authorization.pin_relationships:
        if _covered_by_direct_return(
            rule,
            authorization.return_domains,
            return_domains_active=return_domains_active,
        ):
            continue
        if any(pin.count(".") != 1 for pin in rule.pins):
            raise IncompleteGerberEvidence(
                f"Pin relationship {rule.id} contains a pin without exact reference.pad identity"
            )

        observed_pads = tuple(pads_by_id.get(pin.casefold()) for pin in rule.pins)
        observed_nets = tuple(None if pad is None else pad.net for pad in observed_pads)
        present_nets = tuple(net for net in observed_nets if net is not None)
        net_keys = {net.casefold() for net in present_nets}
        if rule.topology == "common_net":
            satisfied = (
                len(observed_pads) == len(rule.pins)
                and all(net is not None for net in observed_nets)
                and len(net_keys) == 1
                and (rule.net is None or next(iter(net_keys)) == rule.net.casefold())
            )
            expected = f"one assigned net{f' named {rule.net}' if rule.net else ''}"
        elif rule.topology == "separate_nets":
            satisfied = (
                len(observed_pads) == len(rule.pins)
                and all(net is not None for net in observed_nets)
                and len(net_keys) == len(rule.pins)
            )
            expected = "a distinct assigned net for each pin"
        elif rule.topology == "assigned":
            satisfied = len(observed_pads) == len(rule.pins) and all(
                net is not None for net in observed_nets
            )
            expected = "exactly one assigned net for each pin"
        else:
            satisfied = all(pad is not None for pad in observed_pads) and all(
                net is None for net in observed_nets
            )
            expected = "no assigned net for each pin"

        if not satisfied:
            findings.append(
                make_topology_finding(
                    "pcb.export_connectivity.pin_relationship_mismatch",
                    f"Authored {rule.topology} pin relationship {rule.id} expects {expected}; "
                    f"current PCB pad nets are {dict(zip(rule.pins, observed_nets, strict=True))}",
                    nets=present_nets,
                    contacts=rule.pins,
                    evidence=source_evidence,
                )
            )
        for pin, pad in zip(rule.pins, observed_pads, strict=True):
            if pad is None:
                continue
            contact = contacts_by_id.get(pin.casefold())
            if rule.topology == "unconnected":
                if contact is not None:
                    findings.append(
                        make_topology_finding(
                            "pcb.export_connectivity.pin_relationship_mismatch",
                            f"Authored unconnected pin relationship {rule.id} includes {pin}, "
                            f"but the exported IPC-D-356 contact is present on net "
                            f"{contact.net!r}",
                            nets=(contact.net,),
                            contacts=(pin,),
                            evidence=source_evidence,
                        )
                    )
                elif pin.casefold() not in unconnected_pad_ids:
                    findings.append(
                        make_topology_finding(
                            "pcb.export_connectivity.pin_relationship_mismatch",
                            f"Authored unconnected pin relationship {rule.id} includes {pin}, "
                            "but the exported IPC-D-356 unconnected-pad record is absent",
                            contacts=(pin,),
                            evidence=source_evidence,
                        )
                    )
                continue
            if contact is None:
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.pin_relationship_mismatch",
                        f"Authored pin relationship {rule.id} includes {pin}, but the exported "
                        "IPC-D-356 contact is absent",
                        nets=() if pad.net is None else (pad.net,),
                        contacts=(pin,),
                        evidence=source_evidence,
                    )
                )
            elif pad.net is None or contact.net.casefold() != pad.net.casefold():
                findings.append(
                    make_topology_finding(
                        "pcb.export_connectivity.pin_relationship_mismatch",
                        f"Authored pin relationship {rule.id} endpoint {pin} has board net "
                        f"{pad.net!r} but exported IPC-D-356 net {contact.net!r}",
                        nets=(contact.net, *((pad.net,) if pad.net is not None else ())),
                        contacts=(pin,),
                        evidence=source_evidence,
                    )
                )
    return tuple(findings)

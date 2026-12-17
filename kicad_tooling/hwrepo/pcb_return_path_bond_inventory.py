"""Check fitted net ties touching a reviewed return domain's native copper."""

from __future__ import annotations

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_pad_union_find import PcbPadUnionFind
from .pcb_return_path_models import PcbReturnDomainRequirement


def pcb_return_bond_inventory(
    domain: PcbReturnDomainRequirement,
    snapshot: PcbConnectivitySnapshot,
    verified_pads: tuple[str, ...],
    *,
    evidence_valid: bool,
    bonds_valid: bool,
) -> ElectricalCheck:
    """Compare fitted ties on endpoint copper with this domain's declared bonds."""
    check_id = f"pcb-return-paths/{domain.id}/bond-inventory"
    if not evidence_valid or not bonds_valid or len(verified_pads) != len(domain.endpoints):
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Bond inventory requires source-matched evidence, verified endpoints and declared bonds.",
        )

    copper = PcbPadUnionFind(snapshot.pads)
    declared = {bond.reference.casefold() for bond in domain.bonds}
    for tie in snapshot.net_ties:
        if tie.reference.casefold() in declared and not tie.dnp:
            for group in tie.pad_groups:
                for pad in group[1:]:
                    copper.join(group[0], pad)
    roots = {copper.find(pad) for pad in verified_pads}
    detached = sorted(
        (
            bond.reference
            for bond in domain.bonds
            if any(
                not any(copper.find(pad) in roots for pad in group if copper.find(pad))
                for group in bond.pad_groups
            )
        ),
        key=str.casefold,
    )
    unexpected = sorted(
        (
            tie.reference
            for tie in snapshot.net_ties
            if not tie.dnp
            and tie.reference.casefold() not in declared
            and any(
                copper.find(pad) in roots
                for group in tie.pad_groups
                for pad in group
                if copper.find(pad)
            )
        ),
        key=str.casefold,
    )
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if unexpected or detached else "PASS",
        detail=(
            "; ".join(
                message
                for message in (
                    "Undeclared fitted ties on reviewed return copper: " + ", ".join(unexpected)
                    if unexpected
                    else "",
                    "Declared ties detached from reviewed return copper: " + ", ".join(detached)
                    if detached
                    else "",
                )
                if message
            )
            or "All fitted ties on reviewed return copper are declared and connected."
        ),
    )

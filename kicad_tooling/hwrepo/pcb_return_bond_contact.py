"""Check explicit direct copper-pad contact requirements for a net tie."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbNetTieObservation
from .pcb_return_path_models import PcbReturnBondRequirement


def return_bond_contact_check(
    domain_id: str,
    bond: PcbReturnBondRequirement,
    observed: PcbNetTieObservation | None,
    evidence_valid: bool,
) -> ElectricalCheck:
    """Require each declared group to be connected by direct pad shape contacts."""
    check_id = f"pcb-return-paths/{domain_id}/bond-contact/{bond.reference}"
    if not evidence_valid or observed is None or observed.direct_pad_contacts is None:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Direct pad contact requires source-matched native net-tie geometry.",
        )
    if observed.dnp or observed.footprint != bond.footprint:
        return ElectricalCheck(
            id=check_id,
            status="FAIL",
            detail="The reviewed net tie is not fitted or has a different footprint.",
        )
    edges = tuple((a.casefold(), b.casefold()) for a, b in observed.direct_pad_contacts)
    disconnected: list[str] = []
    for group in bond.pad_groups:
        members = {pin.casefold() for pin in group}
        reached = {min(members)}
        while True:
            expanded = reached | {
                pin
                for edge in edges
                if set(edge) <= members and set(edge) & reached
                for pin in edge
            }
            if expanded == reached:
                break
            reached = expanded
        if reached != members:
            disconnected.append(", ".join(sorted(members - reached)))
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if disconnected else "PASS",
        detail=(
            "No direct pad-shape contact path to: " + "; ".join(disconnected)
            if disconnected
            else "All reviewed bridge pads have direct native shape contact paths."
        ),
    )

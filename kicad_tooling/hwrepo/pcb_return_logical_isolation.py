"""Logical net separation between independently declared return domains."""

from .electrical_report_models import ElectricalCheck
from .pcb_connectivity_observations import PcbPadConnectivityObservation


def return_logical_isolation_check(
    left_id: str,
    right_id: str,
    left_pads: tuple[str, ...],
    right_pads: tuple[str, ...],
    pads: dict[str, PcbPadConnectivityObservation],
    *,
    complete: bool,
) -> ElectricalCheck:
    """Check native net assignments independently of physical copper connectivity."""
    check_id = f"pcb-return-paths/logical-isolation/{left_id}/{right_id}"
    if not complete:
        return ElectricalCheck(
            id=check_id,
            status="NOT_RUN",
            detail="Logical isolation requires source-matched verified endpoints in both domains.",
        )
    left = {pads[pad.casefold()].net for pad in left_pads}
    right = {pads[pad.casefold()].net for pad in right_pads}
    if None in left or None in right:
        return ElectricalCheck(
            id=check_id, status="NOT_RUN", detail="A reviewed return pad has no native net."
        )
    shared = sorted(str(net) for net in left & right)
    return ElectricalCheck(
        id=check_id,
        status="FAIL" if shared else "PASS",
        detail=(
            f"Separate return domains share native net assignments: {', '.join(shared)}. "
            "Disconnected copper does not establish logical isolation."
            if shared
            else "The reviewed return domains have distinct native net assignments."
        ),
    )


def witnessed_return_net_collision(
    left_pads: tuple[str, ...],
    right_pads: tuple[str, ...],
    pads: dict[str, PcbPadConnectivityObservation],
) -> str | None:
    """Identify a shared net from already identity-verified endpoints."""
    left = {pads[pad.casefold()].net for pad in left_pads}
    right = {pads[pad.casefold()].net for pad in right_pads}
    shared = sorted(net for net in left & right if net is not None)
    return ", ".join(shared) or None

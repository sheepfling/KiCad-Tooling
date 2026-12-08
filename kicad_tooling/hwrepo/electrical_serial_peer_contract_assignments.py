"""Project-authored serial peer pin assignments for contract checks."""

from __future__ import annotations

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending

from .electrical_contract_consistency import AuthoredPinNetAssignment
from .serial_peer_models import (
    SerialDirectPeerRequirement,
    SerialEndpointRequirement,
    SerialPeerAnalysis,
    SerialShiftedPeerRequirement,
)


def serial_peer_authored_pin_net_assignments(
    analysis: SerialPeerAnalysis | AnalysisNotApplicable | AnalysisPending | None,
) -> tuple[AuthoredPinNetAssignment, ...]:
    """Project exact serial endpoint, bridge, and reference-bond maps into rows."""
    if not isinstance(analysis, SerialPeerAnalysis):
        return ()

    rows: list[AuthoredPinNetAssignment] = []
    for link in analysis.links:
        prefix = f"serial peer link {link.id!r}"
        endpoints: list[tuple[str, SerialEndpointRequirement]] = [("endpoint", link.endpoint)]
        if isinstance(link.peer, (SerialDirectPeerRequirement, SerialShiftedPeerRequirement)):
            endpoints.append(("peer", link.peer.endpoint))

        for role, endpoint in endpoints:
            mappings = (("TX", endpoint.tx), ("RX", endpoint.rx)) + tuple(
                ("reference", item) for item in endpoint.reference_pins
            )
            rows.extend(
                AuthoredPinNetAssignment(
                    pin=item.pin,
                    net=item.net,
                    source=f"{prefix} {role} {pin_role} pin map",
                )
                for pin_role, item in mappings
            )

        if isinstance(link.peer, SerialShiftedPeerRequirement):
            for bridge in link.peer.bridges:
                for path in bridge.paths:
                    for side, pin, net in (
                        ("from", path.from_pin, path.from_net),
                        ("to", path.to_pin, path.to_net),
                    ):
                        rows.append(
                            AuthoredPinNetAssignment(
                                pin=pin,
                                net=net,
                                source=(
                                    f"{prefix} bridge {bridge.reference!r} "
                                    f"{path.direction} {side} pin map"
                                ),
                            )
                        )

        if link.reference_bond is not None:
            bond = link.reference_bond
            for side, pin, net in (
                ("side A", bond.side_a_pin, bond.side_a_net),
                ("side B", bond.side_b_pin, bond.side_b_net),
            ):
                rows.append(
                    AuthoredPinNetAssignment(
                        pin=pin,
                        net=net,
                        source=f"{prefix} reference bond {bond.reference!r} {side} pin map",
                    )
                )

    return tuple(rows)

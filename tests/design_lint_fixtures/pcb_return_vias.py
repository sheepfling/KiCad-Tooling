"""Synthetic via observations for geometric return-path tests."""

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation


def synthetic_return_vias(points: tuple[int, ...]) -> list[PcbViaObservation]:
    return [
        PcbViaObservation(
            id=f"{index:064x}",
            net="0V_PWM",
            x_nm=x,
            y_nm=0,
            start_layer="F.Cu",
            end_layer="B.Cu",
            diameter_nm=800_000,
            drill_nm=300_000,
            kind="through",
            multiplicity=1,
        )
        for index, x in enumerate(points)
    ]

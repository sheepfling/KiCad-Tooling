"""Synthetic native via geometry for placed microvia review tests."""

from hashlib import sha256

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth, PcbViaObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot


def synthetic_microvia(
    number: int, *, kind: str = "micro", inner: int = 400_000
) -> PcbViaObservation:
    return PcbViaObservation(
        id=sha256(str(number).encode()).hexdigest(),
        net=None,
        x_nm=number,
        y_nm=0,
        start_layer="F.Cu",
        end_layer="In1.Cu",
        diameter_nm=600_000,
        drill_nm=200_000,
        kind=kind,
        multiplicity=1,
        layer_widths=(
            PcbViaLayerWidth(layer="F.Cu", diameter_nm=600_000),
            PcbViaLayerWidth(layer="In1.Cu", diameter_nm=inner),
        ),
    )


def synthetic_microvia_snapshot(vias: tuple[PcbViaObservation, ...]) -> PcbConnectivitySnapshot:
    return PcbConnectivitySnapshot(
        schema_version="18",
        board_sha256="a" * 64,
        kicad_version="10.0.5",
        image="synthetic",
        probe_sha256="b" * 64,
        zones_refilled=True,
        pads=(),
        net_ties=(),
        zones=(),
        vias=vias,
        access_probe_observations=(),
        access_probe_requests_sha256=None,
        tracks=(),
        copper_layers=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"),
        rule_areas=(),
        footprints=(),
        footprint_outlines=(),
        touch_pad_clearance_observations=(),
        touch_pad_clearance_requests_sha256=None,
    )

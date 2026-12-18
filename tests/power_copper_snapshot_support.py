"""Current-schema synthetic snapshots for power copper tests."""

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbPadConnectivityObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from tests.design_lint_fixtures.pcb_return_paths import snapshot


def power_copper_snapshot(
    pads: tuple[PcbPadConnectivityObservation, ...],
) -> PcbConnectivitySnapshot:
    """Supply the explicit inventories required by the current native probe."""
    footprints = {
        pad.pad.rsplit(".", 1)[0]: PcbFootprintPlacementObservation(
            reference=pad.pad.rsplit(".", 1)[0],
            footprint=pad.footprint,
            dnp=pad.dnp,
            value="Synthetic",
            position_nm=(0, 0),
            orientation_microdegrees=0,
            side="F.Cu",
        )
        for pad in pads
    }
    raw = snapshot(pads).model_dump()
    raw.update(
        schema_version="18",
        access_probe_observations=(),
        access_probe_requests_sha256=None,
        tracks=(),
        copper_layers=("F.Cu", "B.Cu"),
        rule_areas=(),
        footprints=tuple(footprints.values()),
        footprint_outlines=(),
        touch_pad_clearance_observations=(),
        touch_pad_clearance_requests_sha256=None,
    )
    return PcbConnectivitySnapshot.model_validate(raw)

"""Shared thermal islands must themselves meet the authored area minimum."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbZoneFilledIslandObservation,
    PcbZoneIdentity,
    PcbZoneIslandIdentity,
    PcbZoneObservation,
)
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import evaluate_pcb_thermal_via_requirement
from tests.pcb_thermal_via_support import requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


def test_shared_small_island_cannot_borrow_area_from_another_island() -> None:
    observed = snapshot()
    zone_id = "12345678-1234-5678-1234-567812345678"
    first = PcbZoneIslandIdentity(uuid=zone_id, layer="B.Cu", island_index=0)
    second = first.model_copy(update={"island_index": 1})
    zone = PcbZoneObservation(
        uuid=zone_id,
        layer="B.Cu",
        name="Synthetic",
        net="PGND",
        filled_island_count=2,
        unanchored_pad_island_indexes=(),
        filled_islands=(
            PcbZoneFilledIslandObservation(
                island_index=0, outline_nm=((0, 0), (1000, 0), (0, 1000))
            ),
            PcbZoneFilledIslandObservation(
                island_index=1, outline_nm=((0, 0), (2000000, 0), (0, 2000000))
            ),
        ),
    )
    target = observed.pads[0].model_copy(
        update={
            "connected_zones": (PcbZoneIdentity(uuid=zone_id, layer="B.Cu"),),
            "connected_islands": (first, second),
        }
    )
    peer = target.model_copy(
        update={"pad": "U2.1", "connected_islands": (first,), "connected_pads": ("U2.1",)}
    )
    observed = type(observed).model_validate(
        {
            **observed.model_dump(),
            "pads": (target, peer),
            "zones": (zone,),
            "footprints": (
                observed.footprints[0],
                observed.footprints[0].model_copy(update={"reference": "U2"}),
            ),
        }
    )
    req = requirement().model_copy(
        update={
            "required_direct_plane_layers": ("B.Cu",),
            "minimum_direct_plane_area_um2": 1,
            "shared_plane_pads": ("U2.1",),
        }
    )
    nets = {("u1", "1"): "PGND", ("u2", "1"): "PGND"}
    fault = evaluate_pcb_thermal_via_requirement(req, observed, nets)
    assert fault.status == "INCOMPLETE"
    assert fault.plane_peers[0].shared_layers == ()
    peer = peer.model_copy(update={"connected_islands": (second,)})
    corrected = observed.model_copy(update={"pads": (target, peer)})
    control = evaluate_pcb_thermal_via_requirement(req, corrected, nets)
    assert control.status == "COMPLETE"
    assert control.plane_peers[0].shared_layers == ("B.Cu",)
    assert control.plane_peers[0].shared_islands == (second,)
    altered = control.model_dump()
    altered["plane_peers"][0]["shared_islands"] = (first.model_dump(),)
    with pytest.raises(ValidationError, match="area-qualified contours"):
        type(control).model_validate(altered)
    data = control.model_dump()
    data["direct_plane_contours"] = tuple(
        item for item in data["direct_plane_contours"] if item["identity"]["island_index"] == 0
    )
    data["direct_plane_areas_twice_nm2"] = {"b.cu": 1_000_000}
    data["status"] = "INCOMPLETE"
    data["issues"] = ("Synthetic incomplete result.",)
    with pytest.raises(ValidationError, match="area-qualified contours"):
        type(control).model_validate(data)

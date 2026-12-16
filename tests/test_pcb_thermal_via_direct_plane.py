"""Check project-authored direct plane layers for thermal vias."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_pcb_thermal_via_candidate_evidence import (
    pcb_thermal_via_coverage_candidates,
)
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from tests.pcb_thermal_via_support import (
    NETLIST_SHA256,
    netlist,
    requirement,
    snapshot,
    source_evidence,
    thermal_map,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


def _coverage(authored, observed):
    return pcb_thermal_via_coverage(
        authored,
        evidence=source_evidence(observed),
        netlist_sha256=NETLIST_SHA256,
        netlist=netlist(),
        mode="review",
    )


def test_thermal_via_direct_plane_requires_matching_filled_island_on_each_layer() -> None:
    from kicad_tooling.hwrepo.pcb_connectivity_observations import (
        PcbZoneFilledIslandObservation,
        PcbZoneIslandIdentity,
        PcbZoneObservation,
    )

    observed = snapshot()
    zone_id = "12345678-1234-5678-1234-567812345678"
    zone = PcbZoneObservation(
        uuid=zone_id,
        layer="B.Cu",
        name="Synthetic plane",
        net="PGND",
        filled_island_count=1,
        unanchored_pad_island_indexes=(),
        filled_islands=(
            PcbZoneFilledIslandObservation(
                island_index=0, outline_nm=((0, 0), (1000, 0), (0, 1000))
            ),
        ),
    )
    island = PcbZoneIslandIdentity(uuid=zone_id, layer="B.Cu", island_index=0)
    from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbZoneIdentity

    pad = observed.pads[0].model_copy(
        update={
            "connected_zones": (PcbZoneIdentity(uuid=zone_id, layer="B.Cu"),),
            "connected_islands": (island,),
        }
    )
    observed = type(observed).model_validate(
        {
            **observed.model_dump(),
            "pads": (pad,),
            "zones": (zone,),
        }
    )
    req = requirement().model_copy(update={"required_direct_plane_layers": ("B.Cu",)})
    control = _coverage(thermal_map(req), observed)
    assert control.status == "COMPLETE"
    assert control.entries[0].direct_plane_islands == (island,)
    stale = observed.model_copy(update={"zones_refilled": False})
    assert _coverage(thermal_map(req), stale).status == "INCOMPLETE"
    with pytest.raises(ValidationError, match="refilled zones"):
        entry = control.entries[0]
        type(entry).model_validate({**entry.model_dump(), "plane_zones_refilled": False})
    fault = req.model_copy(update={"required_direct_plane_layers": ("F.Cu", "B.Cu")})
    report = _coverage(thermal_map(fault), observed)
    assert report.status == "INCOMPLETE"
    (finding,) = pcb_thermal_via_coverage_candidates(report)
    assert finding.evidence["required_direct_plane_layers"] == ("F.Cu", "B.Cu")
    with pytest.raises(ValidationError, match="belong to the copper stack"):
        type(req).model_validate({**req.model_dump(), "required_direct_plane_layers": ("In1.Cu",)})


def test_thermal_plane_peers_require_same_island_not_just_same_net() -> None:
    from kicad_tooling.hwrepo.pcb_connectivity_observations import (
        PcbZoneFilledIslandObservation,
        PcbZoneIslandIdentity,
        PcbZoneObservation,
    )
    from kicad_tooling.hwrepo.pcb_thermal_via_shared_plane import shared_plane_peers

    zone_id = "12345678-1234-5678-1234-567812345678"
    first = PcbZoneIslandIdentity(uuid=zone_id, layer="B.Cu", island_index=0)
    second = first.model_copy(update={"island_index": 1})
    zone = PcbZoneObservation(
        uuid=zone_id,
        layer="B.Cu",
        name="Synthetic plane",
        net="PGND",
        filled_island_count=2,
        unanchored_pad_island_indexes=(),
        filled_islands=tuple(
            PcbZoneFilledIslandObservation(
                island_index=i, outline_nm=((i * 2000, 0), (i * 2000 + 1000, 0), (i * 2000, 1000))
            )
            for i in range(2)
        ),
    )
    observed = snapshot()
    target = observed.pads[0].model_copy(
        update={
            "connected_zones": (first,),
            "connected_islands": (first,),
        }
    )
    peer = target.model_copy(
        update={
            "pad": "U2.1",
            "connected_pads": ("U2.1",),
            "connected_zones": (second,),
            "connected_islands": (second,),
        }
    )
    observed = type(observed).model_validate(
        {
            **observed.model_dump(),
            "pads": (target, peer),
            "footprints": (
                observed.footprints[0],
                observed.footprints[0].model_copy(update={"reference": "U2"}),
            ),
            "zones": (zone,),
        }
    )
    nets = {("u2", "1"): "PGND"}
    (separate,) = shared_plane_peers(("U2.1",), (first,), observed, nets, "PGND")
    assert separate.shared_layers == ()
    peer = peer.model_copy(update={"connected_zones": (first,), "connected_islands": (first,)})
    observed = type(observed).model_validate(
        {
            **observed.model_dump(),
            "pads": (target, peer),
            "zones": (zone.model_copy(update={"unanchored_pad_island_indexes": (1,)}),),
        }
    )
    (shared,) = shared_plane_peers(("U2.1",), (first,), observed, nets, "PGND")
    assert shared.shared_layers == ("B.Cu",)
    (stale,) = shared_plane_peers(("U2.1",), (first,), observed, {("u2", "1"): "OTHER"}, "PGND")
    assert stale.shared_layers == ()
    req = requirement().model_copy(update={"required_direct_plane_layers": ("B.Cu",)})
    with pytest.raises(ValidationError, match="unique peers"):
        type(req).model_validate({**req.model_dump(), "shared_plane_pads": ("U1.1",)})


def test_thermal_plane_area_subtracts_holes_and_checks_retained_contours() -> None:
    from kicad_tooling.hwrepo.pcb_connectivity_observations import (
        PcbZoneFilledIslandObservation,
        PcbZoneIdentity,
        PcbZoneIslandIdentity,
        PcbZoneObservation,
    )

    zone_id = "12345678-1234-5678-1234-567812345678"
    island = PcbZoneIslandIdentity(uuid=zone_id, layer="B.Cu", island_index=0)
    contour = PcbZoneFilledIslandObservation(
        island_index=0,
        outline_nm=((0, 0), (2000000, 0), (2000000, 2000000), (0, 2000000)),
        holes_nm=(((0, 0), (1000000, 0), (1000000, 1000000), (0, 1000000)),),
    )
    zone = PcbZoneObservation(
        uuid=zone_id,
        layer="B.Cu",
        name="Synthetic",
        net="PGND",
        filled_island_count=1,
        unanchored_pad_island_indexes=(),
        filled_islands=(contour,),
    )
    observed = snapshot()
    pad = observed.pads[0].model_copy(
        update={
            "connected_zones": (PcbZoneIdentity(uuid=zone_id, layer="B.Cu"),),
            "connected_islands": (island,),
        }
    )
    observed = type(observed).model_validate(
        {
            **observed.model_dump(),
            "pads": (pad,),
            "zones": (zone,),
        }
    )
    req = requirement().model_copy(
        update={
            "required_direct_plane_layers": ("B.Cu",),
            "minimum_direct_plane_area_um2": 3_000_000,
        }
    )
    control = _coverage(thermal_map(req), observed)
    assert control.status == "COMPLETE"
    entry = control.entries[0]
    assert entry.direct_plane_areas_twice_nm2 == {"b.cu": 6_000_000_000_000}
    fault = req.model_copy(update={"minimum_direct_plane_area_um2": 3_000_001})
    assert _coverage(thermal_map(fault), observed).status == "INCOMPLETE"
    with pytest.raises(ValidationError, match="match retained contours"):
        type(entry).model_validate(
            {**entry.model_dump(), "direct_plane_areas_twice_nm2": {"b.cu": 1}}
        )

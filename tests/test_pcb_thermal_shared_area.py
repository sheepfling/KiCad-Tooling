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
from kicad_tooling.hwrepo.pcb_thermal_via_shared_plane import common_thermal_plane_layers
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


def test_all_peers_must_share_one_island_when_required() -> None:
    from kicad_tooling.hwrepo.pcb_thermal_via_shared_plane import ThermalPlanePeerObservation

    first = PcbZoneIslandIdentity(
        uuid="12345678-1234-5678-1234-567812345678", layer="B.Cu", island_index=0
    )
    second = first.model_copy(update={"island_index": 1})
    peer = ThermalPlanePeerObservation(
        pad="U2.1",
        observed_net="PGND",
        schematic_net="PGND",
        dnp=False,
        shared_layers=("B.Cu",),
        shared_islands=(first,),
    )
    other = peer.model_copy(update={"pad": "U3.1", "shared_islands": (second,)})
    assert common_thermal_plane_layers((peer, other)) == set()
    assert common_thermal_plane_layers(
        (peer, other.model_copy(update={"shared_islands": (first,)}))
    ) == {"b.cu"}
    with pytest.raises(ValidationError, match="mapped peer pads"):
        type(requirement()).model_validate(
            {**requirement().model_dump(), "require_common_plane_island": True}
        )


def test_common_island_policy_changes_coverage_and_validates_saved_evidence() -> None:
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
        filled_islands=tuple(
            PcbZoneFilledIslandObservation(
                island_index=i, outline_nm=((0, 0), (1000, 0), (0, 1000))
            )
            for i in range(2)
        ),
    )
    target = observed.pads[0].model_copy(
        update={
            "connected_zones": (PcbZoneIdentity(uuid=zone_id, layer="B.Cu"),),
            "connected_islands": (first, second),
        }
    )
    peers = tuple(
        target.model_copy(
            update={
                "pad": f"U{i}.1",
                "connected_pads": (f"U{i}.1",),
                "connected_islands": (island,),
            }
        )
        for i, island in ((2, first), (3, second))
    )
    observed = type(observed).model_validate(
        {
            **observed.model_dump(),
            "pads": (target, *peers),
            "zones": (zone,),
            "footprints": tuple(
                observed.footprints[0].model_copy(update={"reference": f"U{i}"})
                for i in range(1, 4)
            ),
        }
    )
    req = requirement().model_copy(
        update={
            "required_direct_plane_layers": ("B.Cu",),
            "shared_plane_pads": ("U2.1", "U3.1"),
        }
    )
    nets = {(f"u{i}", "1"): "PGND" for i in range(1, 4)}
    assert evaluate_pcb_thermal_via_requirement(req, observed, nets).status == "COMPLETE"
    strict = req.model_copy(update={"require_common_plane_island": True})
    fault = evaluate_pcb_thermal_via_requirement(strict, observed, nets)
    assert fault.status == "INCOMPLETE"
    from kicad_tooling.hwrepo.design_lint_pcb_thermal_via_candidate_evidence import (
        pcb_thermal_via_coverage_candidates,
    )
    from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
    from tests.pcb_thermal_via_support import NETLIST_SHA256, netlist, source_evidence, thermal_map

    native_netlist = netlist()
    from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract

    native_netlist = native_netlist.model_copy(
        update={
            "nets": {"PGND": ("U1.1", "U2.1", "U3.1")},
            "components": {
                **native_netlist.components,
                **{
                    f"U{i}": ComponentContract(value="Synthetic", footprint="Synthetic:ThermalPad")
                    for i in (2, 3)
                },
            },
            "component_pin_numbers": {f"U{i}": ("1",) for i in (1, 2, 3)},
        }
    )
    report = pcb_thermal_via_coverage(
        thermal_map(strict),
        evidence=source_evidence(observed),
        netlist_sha256=NETLIST_SHA256,
        netlist=native_netlist,
        mode="review",
    )
    (finding,) = pcb_thermal_via_coverage_candidates(report)
    assert finding.evidence["require_common_plane_island"] == ("true",)
    assert finding.evidence["peer_shared_islands"] == (
        f"U2.1:{zone_id}:B.Cu:0",
        f"U3.1:{zone_id}:B.Cu:1",
    )
    with pytest.raises(ValidationError, match="mapped peer evidence"):
        type(fault).model_validate({**fault.model_dump(), "required_direct_plane_layers": None})
    with pytest.raises(ValidationError, match="common shared islands"):
        type(fault).model_validate({**fault.model_dump(), "status": "COMPLETE", "issues": ()})
    peer = peers[1].model_copy(update={"connected_islands": (first,)})
    corrected = observed.model_copy(update={"pads": (target, peers[0], peer)})
    assert evaluate_pcb_thermal_via_requirement(strict, corrected, nets).status == "COMPLETE"


def test_thermal_map_rejects_conflicting_shared_pad_nets() -> None:
    from kicad_tooling.hwrepo.pcb_thermal_via_models import PcbThermalViaMap

    first = requirement().model_copy(
        update={
            "required_direct_plane_layers": ("B.Cu",),
            "shared_plane_pads": ("U2.1",),
        }
    )
    second = first.model_copy(
        update={
            "id": "u2-return",
            "reference": "U2",
            "pad": "U2.1",
            "net": "OTHER",
            "shared_plane_pads": None,
        }
    )
    with pytest.raises(ValidationError, match="disagree on net"):
        PcbThermalViaMap(basis="Synthetic map", requirements=(first, second))
    valid = second.model_copy(update={"net": first.net})
    assert (
        len(PcbThermalViaMap(basis="Synthetic map", requirements=(first, valid)).requirements) == 2
    )
    other = valid.model_copy(
        update={"id": "u1-other", "reference": "U1", "pad": "U1.2", "footprint": "Other:Package"}
    )
    with pytest.raises(ValidationError, match="component footprint"):
        PcbThermalViaMap(basis="Synthetic map", requirements=(first, other))


@pytest.mark.parametrize("pad", ["U1", "U1.1.2"])
def test_thermal_map_requires_exact_component_pad_identities(pad: str) -> None:
    data = requirement().model_dump()
    with pytest.raises(ValidationError, match="exact component reference"):
        type(requirement()).model_validate({**data, "pad": pad})
    with pytest.raises(ValidationError, match="unique peers"):
        type(requirement()).model_validate(
            {
                **data,
                "required_direct_plane_layers": ("B.Cu",),
                "shared_plane_pads": (pad,),
            }
        )


def test_thermal_quadrants_exclude_axes_and_validate_saved_centers() -> None:
    from kicad_tooling.hwrepo.pcb_thermal_via_spread import occupied_via_quadrants

    assert occupied_via_quadrants(((1, 1), (-1, 1), (0, -1), (1, 0), (0, 0)), (0, 0)) == (
        "++",
        "-+",
    )
    req = requirement(minimum=2).model_copy(update={"minimum_occupied_quadrants": 2})
    fault = evaluate_pcb_thermal_via_requirement(req, snapshot(), {("u1", "1"): "PGND"})
    assert fault.status == "INCOMPLETE"
    from kicad_tooling.hwrepo.design_lint_pcb_thermal_via_candidate_evidence import (
        pcb_thermal_via_coverage_candidates,
    )
    from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
    from tests.pcb_thermal_via_support import NETLIST_SHA256, netlist, source_evidence, thermal_map

    report = pcb_thermal_via_coverage(
        thermal_map(req),
        evidence=source_evidence(snapshot()),
        netlist_sha256=NETLIST_SHA256,
        netlist=netlist(),
        mode="review",
    )
    (finding,) = pcb_thermal_via_coverage_candidates(report)
    assert finding.evidence["minimum_occupied_quadrants"] == ("2",)
    control = evaluate_pcb_thermal_via_requirement(
        req, snapshot(connected_offsets_nm=((100, 100), (-100, -100))), {("u1", "1"): "PGND"}
    )
    assert control.status == "COMPLETE"
    assert control.occupied_quadrants == ("++", "--")
    with pytest.raises(ValidationError, match="quadrants must match"):
        type(control).model_validate({**control.model_dump(), "occupied_quadrants": ("++",)})
    with pytest.raises(ValidationError):
        type(req).model_validate({**req.model_dump(), "minimum_occupied_quadrants": 5})


@pytest.mark.parametrize("drill_nm", [600_000, 600_001])
def test_invalid_via_annulus_cannot_count_without_optional_limits(drill_nm: int) -> None:
    observed = snapshot()
    req = requirement(minimum=2)
    bad_via = observed.vias[0].model_copy(update={"drill_nm": drill_nm})
    invalid = observed.model_copy(update={"vias": (bad_via, *observed.vias[1:])})
    nets = {("u1", "1"): "PGND"}
    fault = evaluate_pcb_thermal_via_requirement(req, invalid, nets)
    assert fault.status == "INCOMPLETE"
    assert fault.connected_via_count == 1
    assert any(via.disposition == "VIA_INVALID_ANNULAR_GEOMETRY" for via in fault.vias)
    assert evaluate_pcb_thermal_via_requirement(req, observed, nets).status == "COMPLETE"
    data = fault.model_dump()
    vias = list(data["vias"])
    index = next(i for i, via in enumerate(vias) if via["id"] == bad_via.id)
    vias[index].update({"counted": True, "disposition": "COUNTED"})
    with pytest.raises(ValidationError, match="dimension"):
        type(fault).model_validate({**data, "vias": tuple(vias)})

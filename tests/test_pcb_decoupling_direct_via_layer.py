"""Combined direct-track and mounting-side requirements use the same layer."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbTrackObservation
from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import CAP, IC, mapping, placement, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def test_direct_track_must_use_mounting_layer_when_enabled() -> None:
    observed = snapshot(return_vias_nm={"C1": ((80000, 20000),)})
    track = PcbTrackObservation(
        uuid="00000000-0000-0000-0000-000000000001",
        net="GND",
        layer="F.Cu",
        width_nm=250000,
        start_nm=(80000, 20000),
        end_nm=(90000, 20000),
        geometry_kind="segment",
        start_pads=("C1.2",),
        end_vias=(observed.vias[0].id,),
    )
    observed = observed.model_copy(
        update={
            "schema_version": "8",
            "tracks": (track,),
            "footprints": (placement("U1", IC, "F.Cu"), placement("C1", CAP, "F.Cu")),
        }
    )
    req = requirement(maximum_return_via_um=100).model_copy(
        update={
            "require_direct_return_via_track": True,
            "require_return_via_mounting_side": True,
        }
    )
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "COMPLETE"
    assert entry.candidates[0].direct_return_via_track_layer == "F.Cu"
    opposite = observed.model_copy(update={"tracks": (track.model_copy(update={"layer": "B.Cu"}),)})
    assert pcb_decoupling_entries(mapping(req), opposite)[0].status == "INCOMPLETE"
    assert (
        pcb_decoupling_entries(
            mapping(req.model_copy(update={"require_return_via_mounting_side": False})), opposite
        )[0].status
        == "COMPLETE"
    )
    with pytest.raises(ValueError, match="mounting layer"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "candidates": (
                    {**entry.candidates[0].model_dump(), "direct_return_via_track_layer": "B.Cu"},
                ),
            }
        )

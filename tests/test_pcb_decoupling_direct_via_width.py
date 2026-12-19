"""Direct return-via tracks can require an authored minimum width."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbTrackObservation
from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import mapping, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def test_direct_track_width_boundary_and_retained_evidence() -> None:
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
    observed = observed.model_copy(update={"schema_version": "8", "tracks": (track,)})
    req = requirement(maximum_return_via_um=100).model_copy(
        update={
            "require_direct_return_via_track": True,
            "min_direct_return_via_track_width_um": 250,
        }
    )
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "COMPLETE"
    assert entry.candidates[0].direct_return_via_track_width_nm == 250000
    narrow = observed.model_copy(
        update={"tracks": (track.model_copy(update={"width_nm": 249999}),)}
    )
    assert pcb_decoupling_entries(mapping(req), narrow)[0].status == "INCOMPLETE"
    with pytest.raises(ValueError, match="minimum width"):
        type(entry).model_validate(
            {**entry.model_dump(), "min_direct_return_via_track_width_um": 251}
        )


def test_width_requires_direct_track_policy() -> None:
    with pytest.raises(ValueError, match="width limit"):
        type(requirement()).model_validate(
            {**requirement().model_dump(), "min_direct_return_via_track_width_um": 250}
        )

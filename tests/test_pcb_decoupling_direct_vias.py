"""Direct return-via screening uses native endpoint contacts on one track."""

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


def test_direct_track_requires_opposite_pad_and_via_endpoints() -> None:
    observed = snapshot(return_vias_nm={"C1": ((80000, 20000),)})
    via = observed.vias[0].id
    track = PcbTrackObservation(
        uuid="00000000-0000-0000-0000-000000000001",
        net="GND",
        layer="F.Cu",
        width_nm=250000,
        start_nm=(80000, 20000),
        end_nm=(90000, 20000),
        geometry_kind="segment",
        start_pads=("C1.2",),
        end_vias=(via,),
    )
    req = requirement(maximum_return_via_um=100).model_copy(
        update={"require_direct_return_via_track": True}
    )
    direct = observed.model_copy(update={"schema_version": "8", "tracks": (track,)})
    entry = pcb_decoupling_entries(mapping(req), direct)[0]
    assert entry.status == "COMPLETE"
    assert entry.candidates[0].direct_return_via_track == track.uuid
    interior = track.model_copy(update={"start_vias": (via,), "end_vias": ()})
    fault = direct.model_copy(update={"tracks": (interior,)})
    assert pcb_decoupling_entries(mapping(req), fault)[0].status == "INCOMPLETE"
    assert (
        pcb_decoupling_entries(mapping(requirement(maximum_return_via_um=100)), fault)[0].status
        == "COMPLETE"
    )
    with pytest.raises(ValueError, match="direct native track"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "candidates": (
                    {**entry.candidates[0].model_dump(), "direct_return_via_track": None},
                ),
            }
        )


def test_direct_track_requires_distance_limit() -> None:
    with pytest.raises(ValueError, match="maximum via distance"):
        type(requirement()).model_validate(
            {**requirement().model_dump(), "require_direct_return_via_track": True}
        )

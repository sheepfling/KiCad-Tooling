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
                    {
                        **entry.candidates[0].model_dump(),
                        "direct_return_via_track": None,
                        "direct_return_via_track_layer": None,
                        "direct_return_via_track_width_nm": None,
                        "direct_return_via_track_length_squared_nm2": None,
                    },
                ),
            }
        )


def test_direct_track_requires_distance_limit() -> None:
    with pytest.raises(ValueError, match="maximum via distance"):
        type(requirement()).model_validate(
            {**requirement().model_dump(), "require_direct_return_via_track": True}
        )


def test_direct_track_length_uses_exact_squared_boundary() -> None:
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
    observed = observed.model_copy(update={"schema_version": "8", "tracks": (track,)})
    req = requirement(maximum_return_via_um=100).model_copy(
        update={
            "require_direct_return_via_track": True,
            "max_direct_return_via_track_length_um": 10,
        }
    )
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "COMPLETE"
    assert entry.candidates[0].direct_return_via_track_length_squared_nm2 == 10000**2
    longer = track.model_copy(update={"end_nm": (90001, 20000)})
    assert (
        pcb_decoupling_entries(mapping(req), observed.model_copy(update={"tracks": (longer,)}))[
            0
        ].status
        == "INCOMPLETE"
    )
    with pytest.raises(ValueError, match="track length limit"):
        type(entry).model_validate(
            {**entry.model_dump(), "max_direct_return_via_track_length_um": 9}
        )


def test_direct_length_limit_requires_direct_track_policy() -> None:
    with pytest.raises(ValueError, match="direct track length limit"):
        type(requirement()).model_validate(
            {**requirement().model_dump(), "max_direct_return_via_track_length_um": 10}
        )

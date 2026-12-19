"""Return vias must reach the capacitor mounting side when explicitly required."""

import pytest

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import CAP, IC, mapping, placement, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def test_only_connected_vias_reaching_mounting_side_count() -> None:
    observed = snapshot(return_vias_nm={"C1": ((80000, 20000), (90000, 20000))})
    observed = observed.model_copy(
        update={
            "footprints": (placement("U1", IC, "F.Cu"), placement("C1", CAP, "F.Cu")),
            "vias": (
                observed.vias[0].model_copy(
                    update={"start_layer": "In1.Cu", "end_layer": "In2.Cu"}
                ),
                observed.vias[1],
            ),
        }
    )
    base = requirement(maximum_return_via_um=100)
    req = base.model_copy(update={"require_return_via_mounting_side": True})
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "COMPLETE"
    candidate = entry.candidates[0]
    assert candidate.nearest_return_via_span == ("F.Cu", "In1.Cu")
    assert candidate.return_via_distance_nm == 10000
    back = observed.model_copy(
        update={"footprints": (placement("U1", IC, "F.Cu"), placement("C1", CAP, "B.Cu"))}
    )
    assert pcb_decoupling_entries(mapping(req), back)[0].status == "INCOMPLETE"
    assert pcb_decoupling_entries(mapping(base), back)[0].status == "COMPLETE"
    assert pcb_decoupling_entries(mapping(req), snapshot())[0].status == "INCOMPLETE"


def test_saved_selection_requires_a_matching_via_span() -> None:
    observed = snapshot(return_vias_nm={"C1": ((80000, 20000),)})
    observed = observed.model_copy(
        update={"footprints": (placement("U1", IC, "F.Cu"), placement("C1", CAP, "F.Cu"))}
    )
    req = requirement(maximum_return_via_um=100).model_copy(
        update={"require_return_via_mounting_side": True}
    )
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    candidate = entry.candidates[0]
    with pytest.raises(ValueError, match="mounting side"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "candidates": (
                    {**candidate.model_dump(), "nearest_return_via_span": ("In1.Cu", "In2.Cu")},
                ),
            }
        )


def test_mounting_side_requires_a_via_distance_limit() -> None:
    with pytest.raises(ValueError, match="maximum via distance"):
        type(requirement()).model_validate(
            {**requirement().model_dump(), "require_return_via_mounting_side": True}
        )

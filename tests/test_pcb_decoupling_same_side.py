"""Mapped decoupling can require matching native footprint sides."""

import pytest

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbFootprintPlacementObservation
from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import CAP, IC, mapping, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def placement(reference: str, footprint: str, side: str) -> PcbFootprintPlacementObservation:
    return PcbFootprintPlacementObservation.model_validate(
        {
            "reference": reference,
            "footprint": footprint,
            "dnp": False,
            "position_nm": (0, 0),
            "orientation_microdegrees": 0,
            "side": side,
        }
    )


@pytest.mark.parametrize(
    ("side", "footprint", "expected"),
    (("F.Cu", CAP, "COMPLETE"), ("B.Cu", CAP, "INCOMPLETE"), ("F.Cu", "Wrong:Cap", "INCOMPLETE")),
)
def test_same_side_requires_matching_native_placements(
    side: str, footprint: str, expected: str
) -> None:
    observed = snapshot()
    observed = observed.model_copy(
        update={"footprints": (placement("U1", IC, "F.Cu"), placement("C1", footprint, side))}
    )
    req = requirement().model_copy(update={"require_same_side": True})
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == expected
    assert entry.candidates[0].same_side_verified == (expected == "COMPLETE")
    assert entry.candidates[0].ic_side == "F.Cu"
    assert entry.candidates[0].capacitor_side == (side if footprint == CAP else None)
    assert pcb_decoupling_entries(mapping(requirement()), observed)[0].status == "COMPLETE"


def test_missing_placement_evidence_cannot_satisfy_same_side() -> None:
    req = requirement().model_copy(update={"require_same_side": True})
    entry = pcb_decoupling_entries(mapping(req), snapshot())[0]
    assert entry.status == "INCOMPLETE"
    assert any("native footprint evidence" in issue for issue in entry.candidates[0].issues)
    with pytest.raises(ValueError, match="verified same-side"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "status": "COMPLETE",
                "selected_capacitors": ("C1",),
                "candidates": (
                    entry.candidates[0].model_copy(
                        update={"eligible": True, "same_side_verified": None}
                    ),
                ),
            }
        )


def test_retained_side_result_must_match_native_sides() -> None:
    observed = snapshot().model_copy(
        update={"footprints": (placement("U1", IC, "F.Cu"), placement("C1", CAP, "F.Cu"))}
    )
    req = requirement().model_copy(update={"require_same_side": True})
    candidate = pcb_decoupling_entries(mapping(req), observed)[0].candidates[0]
    with pytest.raises(ValueError, match="retained native sides"):
        type(candidate).model_validate({**candidate.model_dump(), "capacitor_side": "B.Cu"})

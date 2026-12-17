"""Exercise authored native footprint triangle geometry."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_placement_triangle import PcbPlacementTriangle
from kicad_tooling.hwrepo.pcb_required_fitted_reference_checks import (
    compare_required_fitted_references,
)
from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
    PcbRequiredFittedReference,
    PcbRequiredFittedReferenceMap,
)
from tests.design_lint_fixtures.pcb_component_inventory import netlist, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.required_fitted_reference"),
]


def test_triangle_area_side_and_missing_evidence() -> None:
    board = snapshot(
        "FID1",
        "FID2",
        "FID3",
        footprint_by_reference={f"FID{i}": "Synthetic:Mark" for i in range(1, 4)},
    )
    first, second, third = board.footprints
    second = second.model_copy(update={"position_nm": (300_000, 0)})
    third = third.model_copy(update={"position_nm": (0, 400_000)})
    board = board.model_copy(update={"footprints": (first, second, third)})
    schematic = netlist(components={"FID1": "Synthetic:Mark"})
    triangle = PcbPlacementTriangle(references=("FID2", "FID3"), minimum_twice_area_um2=120_000)
    requirement = PcbRequiredFittedReference(
        reference="FID1", footprint="Synthetic:Mark", basis="Synthetic", placement_triangle=triangle
    )
    spec = PcbRequiredFittedReferenceMap(basis="Synthetic", requirements=(requirement,))
    assert compare_required_fitted_references(spec, schematic, board) == ()

    for changed, expected in (
        (third.model_copy(update={"position_nm": (400_000, 0)}), "board_triangle_area_mismatch"),
        (third.model_copy(update={"side": "B.Cu"}), "board_triangle_side_mismatch"),
    ):
        fault = board.model_copy(update={"footprints": (first, second, changed)})
        (mismatch,) = compare_required_fitted_references(spec, schematic, fault)
        assert mismatch.violations == (expected,)
        assert type(mismatch).model_validate(mismatch.model_dump()) == mismatch
        with pytest.raises(ValidationError, match="Triangle violations"):
            type(mismatch).model_validate(
                {**mismatch.model_dump(), "violations": ("board_footprint_dnp",)}
            )
    missing = board.model_copy(update={"footprints": (first, second)})
    (mismatch,) = compare_required_fitted_references(spec, schematic, missing)
    assert mismatch.violations == ("board_triangle_anchor_missing",)
    assert mismatch.triangle_anchors[1].position_nm is None


def test_triangle_requires_three_distinct_references() -> None:
    with pytest.raises(ValidationError, match="distinct"):
        PcbPlacementTriangle(references=("FID2", "fid2"), minimum_twice_area_um2=1)
    with pytest.raises(ValidationError):
        PcbPlacementTriangle(references=("FID2", "FID3"), minimum_twice_area_um2=0)
    with pytest.raises(ValidationError, match="three distinct"):
        PcbRequiredFittedReference(
            reference="fid2",
            footprint="Synthetic:Mark",
            basis="Synthetic",
            placement_triangle=PcbPlacementTriangle(
                references=("FID2", "FID3"), minimum_twice_area_um2=1
            ),
        )

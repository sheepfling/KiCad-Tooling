"""Exact continuous intersection of authored placement distance disks."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_placement_position import placement_position_ranges_overlap
from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
    PcbRequiredFittedReference,
    PcbRequiredFittedReferenceMap,
    PcbRequiredFittedReferenceVariant,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.required_fitted_reference"),
]


def test_three_pairwise_overlapping_disks_can_have_no_common_position() -> None:
    disks = (((0, 0), 500_000), ((900_000, 0), 500_000), ((450_000, 800_000), 500_000))
    for index in range(3):
        assert placement_position_ranges_overlap(disks[:index] + disks[index + 1 :])
    assert not placement_position_ranges_overlap(disks)
    assert placement_position_ranges_overlap((*disks[:2], ((450_000, 700_000), 500_000)))
    items = tuple(
        PcbRequiredFittedReference(
            reference="U1",
            footprint="Synthetic:IC",
            basis="Synthetic",
            expected_position_nm=center,
            position_tolerance_um=radius // 1000,
        )
        for center, radius in disks
    )
    with pytest.raises(ValidationError, match="Conflicting physical position"):
        PcbRequiredFittedReferenceMap(
            basis="Synthetic",
            requirements=(items[0],),
            variants=tuple(
                PcbRequiredFittedReferenceVariant(variant=str(index), requirements=(item,))
                for index, item in enumerate(items[1:])
            ),
        )


def test_position_range_tangencies_and_zero_radius_are_inclusive() -> None:
    assert placement_position_ranges_overlap(())
    assert placement_position_ranges_overlap((((0, 0), 5), ((10, 0), 5)))
    assert not placement_position_ranges_overlap((((0, 0), 5), ((11, 0), 5)))
    assert placement_position_ranges_overlap((((0, 0), 0), ((3, 4), 5)))
    assert not placement_position_ranges_overlap((((0, 0), 0), ((3, 4), 4)))

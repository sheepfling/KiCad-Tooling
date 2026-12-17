"""Check exact authored PCB placement centers."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_required_fitted_reference_checks import (
    compare_required_fitted_references,
    required_fitted_reference_map_sha256,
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


def test_position_limit_uses_inclusive_euclidean_distance() -> None:
    board = snapshot("U1", footprint_by_reference={"U1": "Synthetic:IC"})
    schematic = netlist(components={"U1": "Synthetic:IC"})
    req = PcbRequiredFittedReference(
        reference="U1",
        footprint="Synthetic:IC",
        basis="Synthetic placement",
        expected_position_nm=(300_000, 400_000),
        position_tolerance_um=500,
    )
    spec = PcbRequiredFittedReferenceMap(basis="Synthetic assembly", requirements=(req,))
    assert compare_required_fitted_references(spec, schematic, board) == ()
    fault = spec.model_copy(
        update={"requirements": (req.model_copy(update={"position_tolerance_um": 499}),)}
    )
    (mismatch,) = compare_required_fitted_references(fault, schematic, board)
    assert mismatch.violations == ("board_position_mismatch",)
    assert mismatch.observed_position_nm == (0, 0)
    assert required_fitted_reference_map_sha256(spec) != required_fitted_reference_map_sha256(fault)
    with pytest.raises(ValidationError, match="outside the authored tolerance"):
        type(mismatch).model_validate({**mismatch.model_dump(), "position_tolerance_um": 500})


def test_position_tolerance_requires_target() -> None:
    with pytest.raises(ValidationError, match="requires an expected position"):
        PcbRequiredFittedReference(
            reference="U1", footprint="Synthetic:IC", basis="Synthetic", position_tolerance_um=1
        )


@pytest.mark.parametrize(
    "change",
    (
        {"footprint": "Synthetic:Other"},
        {"expected_side": "B.Cu"},
        {"expected_position_nm": (1, 0)},
        {"expected_orientation_microdegrees": 1},
    ),
)
def test_shared_board_rejects_conflicting_exact_placement(change: dict[str, object]) -> None:
    from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
        PcbRequiredFittedReferenceVariant,
    )

    base = PcbRequiredFittedReference(
        reference="U1",
        footprint="Synthetic:IC",
        basis="Synthetic",
        expected_side="F.Cu",
        expected_position_nm=(0, 0),
        expected_orientation_microdegrees=0,
    )
    other = PcbRequiredFittedReference.model_validate(
        {**base.model_dump(), "reference": "u1", **change}
    )
    variant = PcbRequiredFittedReferenceVariant(variant="A", requirements=(other,))
    with pytest.raises(ValidationError, match="Conflicting physical"):
        PcbRequiredFittedReferenceMap(basis="Synthetic", requirements=(base,), variants=(variant,))


def test_shared_board_allows_unconstrained_or_toleranced_placement() -> None:
    from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
        PcbRequiredFittedReferenceVariant,
    )

    base = PcbRequiredFittedReference(
        reference="U1",
        footprint="Synthetic:IC",
        basis="Synthetic",
        expected_position_nm=(0, 0),
        position_tolerance_um=1,
    )
    other = base.model_copy(update={"expected_position_nm": (500, 0)})
    PcbRequiredFittedReferenceMap(
        basis="Synthetic",
        requirements=(base,),
        variants=(PcbRequiredFittedReferenceVariant(variant="A", requirements=(other,)),),
    )


@pytest.mark.parametrize(
    ("base_fields", "overlap_fields", "disjoint_fields"),
    (
        (
            {"expected_position_nm": (0, 0), "position_tolerance_um": 500},
            {"expected_position_nm": (600_000, 800_000), "position_tolerance_um": 500},
            {"expected_position_nm": (600_001, 800_000), "position_tolerance_um": 500},
        ),
        (
            {
                "expected_orientation_microdegrees": 359_000_000,
                "orientation_tolerance_microdegrees": 1_000_000,
            },
            {
                "expected_orientation_microdegrees": 1_000_000,
                "orientation_tolerance_microdegrees": 1_000_000,
            },
            {
                "expected_orientation_microdegrees": 1_000_001,
                "orientation_tolerance_microdegrees": 1_000_000,
            },
        ),
    ),
)
def test_shared_board_rejects_disjoint_tolerance_regions(
    base_fields: dict[str, object],
    overlap_fields: dict[str, object],
    disjoint_fields: dict[str, object],
) -> None:
    from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
        PcbRequiredFittedReferenceVariant,
    )

    identity = {"reference": "U1", "footprint": "Synthetic:IC", "basis": "Synthetic"}
    base = PcbRequiredFittedReference.model_validate({**identity, **base_fields})
    for fields, valid in ((overlap_fields, True), (disjoint_fields, False)):
        other = PcbRequiredFittedReference.model_validate({**identity, **fields})
        payload = {
            "basis": "Synthetic",
            "requirements": (base,),
            "variants": (PcbRequiredFittedReferenceVariant(variant="A", requirements=(other,)),),
        }
        if valid:
            PcbRequiredFittedReferenceMap.model_validate(payload)
        else:
            with pytest.raises(ValidationError, match="Conflicting physical"):
                PcbRequiredFittedReferenceMap.model_validate(payload)


def test_shared_board_rejects_three_pairwise_overlapping_angle_ranges() -> None:
    from kicad_tooling.hwrepo.pcb_placement_angle import placement_angle_ranges_overlap
    from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
        PcbRequiredFittedReferenceVariant,
    )

    angles = ((0, 70_000_000), (120_000_000, 70_000_000), (240_000_000, 70_000_000))
    for index in range(3):
        assert placement_angle_ranges_overlap(angles[:index] + angles[index + 1 :])
    assert not placement_angle_ranges_overlap(angles)
    assert placement_angle_ranges_overlap(((359_000_000, 1_000_000), (1_000_000, 1_000_000)))
    assert placement_angle_ranges_overlap(((0, 180_000_000), (180_000_000, 0)))
    requirements = tuple(
        PcbRequiredFittedReference(
            reference="U1",
            footprint="Synthetic:IC",
            basis="Synthetic",
            expected_orientation_microdegrees=center,
            orientation_tolerance_microdegrees=tolerance,
        )
        for center, tolerance in angles
    )
    with pytest.raises(ValidationError, match="Conflicting physical orientation"):
        PcbRequiredFittedReferenceMap(
            basis="Synthetic",
            requirements=(requirements[0],),
            variants=tuple(
                PcbRequiredFittedReferenceVariant(variant=str(index), requirements=(item,))
                for index, item in enumerate(requirements[1:])
            ),
        )

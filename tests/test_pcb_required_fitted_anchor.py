"""Verify authored relative footprint placement bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_placement_anchor import PcbPlacementAnchor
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


def test_relative_placement_checks_inclusive_bounds_and_missing_anchor() -> None:
    board = snapshot(
        "U1", "FID1", footprint_by_reference={"U1": "Synthetic:IC", "FID1": "Synthetic:Mark"}
    )
    schematic = netlist(components={"U1": "Synthetic:IC"})
    mark = board.footprints[1].model_copy(update={"position_nm": (300_000, 400_000)})
    board = board.model_copy(update={"footprints": (board.footprints[0], mark)})
    anchor = PcbPlacementAnchor(reference="FID1", minimum_distance_um=500, maximum_distance_um=500)
    req = PcbRequiredFittedReference(
        reference="U1",
        footprint="Synthetic:IC",
        basis="Synthetic placement",
        placement_anchor=anchor,
    )
    spec = PcbRequiredFittedReferenceMap(basis="Synthetic", requirements=(req,))
    assert compare_required_fitted_references(spec, schematic, board) == ()
    for changed, expected in (
        (
            anchor.model_copy(update={"maximum_distance_um": 499, "minimum_distance_um": 0}),
            "board_anchor_distance_mismatch",
        ),
        (anchor.model_copy(update={"reference": "FID2"}), "board_anchor_missing"),
    ):
        fault = spec.model_copy(
            update={"requirements": (req.model_copy(update={"placement_anchor": changed}),)}
        )
        (mismatch,) = compare_required_fitted_references(fault, schematic, board)
        assert mismatch.violations == (expected,)
        assert required_fitted_reference_map_sha256(spec) != required_fitted_reference_map_sha256(
            fault
        )
        with pytest.raises(ValidationError):
            type(mismatch).model_validate({**mismatch.model_dump(), "anchor_position_nm": (0, 0)})


def test_relative_placement_rejects_invalid_anchor() -> None:
    with pytest.raises(ValidationError, match="minimum"):
        PcbPlacementAnchor(reference="FID1", minimum_distance_um=2, maximum_distance_um=1)
    with pytest.raises(ValidationError, match="different footprint"):
        PcbRequiredFittedReference(
            reference="U1",
            footprint="Synthetic:IC",
            basis="Synthetic",
            placement_anchor=PcbPlacementAnchor(reference="u1", maximum_distance_um=1),
        )


def test_anchor_identity_and_side_must_match_even_at_valid_distance() -> None:
    board = snapshot(
        "U1", "FID1", footprint_by_reference={"U1": "Synthetic:IC", "FID1": "Synthetic:Mark"}
    )
    schematic = netlist(components={"U1": "Synthetic:IC"})
    anchor = PcbPlacementAnchor(
        reference="FID1",
        expected_footprint="Synthetic:Mark",
        expected_side="F.Cu",
        maximum_distance_um=1,
    )
    requirement = PcbRequiredFittedReference(
        reference="U1", footprint="Synthetic:IC", basis="Synthetic", placement_anchor=anchor
    )
    spec = PcbRequiredFittedReferenceMap(basis="Synthetic", requirements=(requirement,))
    assert compare_required_fitted_references(spec, schematic, board) == ()
    changed = board.footprints[1].model_copy(
        update={"footprint": "Synthetic:Other", "side": "B.Cu"}
    )
    fault = board.model_copy(update={"footprints": (board.footprints[0], changed)})
    (mismatch,) = compare_required_fitted_references(spec, schematic, fault)
    assert mismatch.violations == ("board_anchor_identity_mismatch", "board_anchor_side_mismatch")
    with pytest.raises(ValidationError, match="distinct footprints"):
        type(mismatch).model_validate(
            {**mismatch.model_dump(), "anchor_footprint": "Synthetic:Mark"}
        )


def test_anchor_fitted_requirement_is_optional_and_source_bound() -> None:
    board = snapshot(
        "U1",
        "FID1",
        footprint_by_reference={"U1": "Synthetic:IC", "FID1": "Synthetic:Mark"},
        dnp_by_reference={"FID1": True},
    )
    schematic = netlist(components={"U1": "Synthetic:IC"})
    anchor = PcbPlacementAnchor(reference="FID1", maximum_distance_um=1)
    req = PcbRequiredFittedReference(
        reference="U1", footprint="Synthetic:IC", basis="Synthetic", placement_anchor=anchor
    )
    spec = PcbRequiredFittedReferenceMap(basis="Synthetic", requirements=(req,))
    assert compare_required_fitted_references(spec, schematic, board) == ()
    fault = spec.model_copy(
        update={
            "requirements": (
                req.model_copy(
                    update={"placement_anchor": anchor.model_copy(update={"require_fitted": True})}
                ),
            )
        }
    )
    (mismatch,) = compare_required_fitted_references(fault, schematic, board)
    assert mismatch.violations == ("board_anchor_dnp",)
    assert mismatch.anchor_dnp is True
    with pytest.raises(ValidationError, match="DNP mismatch"):
        type(mismatch).model_validate({**mismatch.model_dump(), "anchor_dnp": False})


def test_shared_board_reconciles_reversed_anchor_distance_bounds() -> None:
    from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
        PcbRequiredFittedReferenceVariant,
    )

    first = PcbRequiredFittedReference(
        reference="U1",
        footprint="Synthetic:IC",
        basis="Synthetic",
        placement_anchor=PcbPlacementAnchor(
            reference="FID1", minimum_distance_um=100, maximum_distance_um=200
        ),
    )
    second = PcbRequiredFittedReference(
        reference="fid1",
        footprint="Synthetic:Mark",
        basis="Synthetic",
        placement_anchor=PcbPlacementAnchor(
            reference="u1", minimum_distance_um=200, maximum_distance_um=300
        ),
    )
    PcbRequiredFittedReferenceMap(basis="Synthetic", requirements=(first, second))
    fault = second.model_copy(
        update={
            "placement_anchor": second.placement_anchor.model_copy(
                update={"minimum_distance_um": 201}
            )
        }
    )
    with pytest.raises(ValidationError, match="Conflicting physical anchor distances"):
        PcbRequiredFittedReferenceMap(
            basis="Synthetic",
            requirements=(first,),
            variants=(PcbRequiredFittedReferenceVariant(variant="A", requirements=(fault,)),),
        )

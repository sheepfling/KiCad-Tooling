"""Check authored PCB placement orientation for required fitted parts."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_component_population import PcbVariantPopulationSource
from kicad_tooling.hwrepo.pcb_placement_angle import placement_angle_distance_microdegrees
from kicad_tooling.hwrepo.pcb_required_fitted_reference_checks import (
    compare_required_fitted_references,
    required_fitted_reference_map_sha256,
)
from kicad_tooling.hwrepo.pcb_required_fitted_reference_models import (
    PcbRequiredFittedReference,
    PcbRequiredFittedReferenceMap,
    PcbRequiredFittedReferenceVariant,
)
from tests.design_lint_fixtures.pcb_component_inventory import netlist, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.required_fitted_reference"),
]


def test_required_orientation_wraps_and_respects_inclusive_tolerance() -> None:
    board = snapshot("U1", footprint_by_reference={"U1": "Synthetic:IC"})
    schematic = netlist(components={"U1": "Synthetic:IC"})
    req = PcbRequiredFittedReference(
        reference="U1",
        footprint="Synthetic:IC",
        basis="Synthetic assembly orientation",
        expected_orientation_microdegrees=359_000_000,
        orientation_tolerance_microdegrees=1_000_000,
    )
    spec = PcbRequiredFittedReferenceMap(basis="Synthetic placement", requirements=(req,))
    assert placement_angle_distance_microdegrees(359_000_000, 0) == 1_000_000
    assert compare_required_fitted_references(spec, schematic, board) == ()
    fault = req.model_copy(update={"orientation_tolerance_microdegrees": 999_999})
    (mismatch,) = compare_required_fitted_references(
        spec.model_copy(update={"requirements": (fault,)}), schematic, board
    )
    assert mismatch.violations == ("board_orientation_mismatch",)
    assert mismatch.observed_orientation_microdegrees == 0
    with pytest.raises(ValidationError, match="outside the authored tolerance"):
        type(mismatch).model_validate(
            {**mismatch.model_dump(), "observed_orientation_microdegrees": 359_000_000}
        )
    assert required_fitted_reference_map_sha256(spec) != required_fitted_reference_map_sha256(
        spec.model_copy(update={"requirements": (fault,)})
    )


def test_named_variant_uses_base_board_orientation() -> None:
    board = snapshot("U1", footprint_by_reference={"U1": "Synthetic:IC"})
    schematic = netlist(components={"U1": "Synthetic:IC"})
    req = PcbRequiredFittedReference(
        reference="U1",
        footprint="Synthetic:IC",
        basis="Synthetic assembly orientation",
        expected_orientation_microdegrees=180_000_000,
    )
    spec = PcbRequiredFittedReferenceMap(
        basis="Synthetic placement",
        variants=(PcbRequiredFittedReferenceVariant(variant="A", requirements=(req,)),),
    )
    variant = PcbVariantPopulationSource(
        variant="A", netlist=schematic, board_references=("U1",), fitted_board_references=("U1",)
    )
    (mismatch,) = compare_required_fitted_references(spec, schematic, board, (variant,))
    assert mismatch.variant == "A"
    assert mismatch.violations == ("board_orientation_mismatch",)


@pytest.mark.parametrize(
    "changes",
    (
        {"orientation_tolerance_microdegrees": 1},
        {"expected_orientation_microdegrees": 360_000_000},
        {"expected_orientation_microdegrees": 0, "orientation_tolerance_microdegrees": 180_000_001},
    ),
)
def test_invalid_orientation_requirements_are_rejected(changes: dict[str, int]) -> None:
    with pytest.raises(ValidationError):
        PcbRequiredFittedReference.model_validate(
            {"reference": "U1", "footprint": "Synthetic:IC", "basis": "Synthetic", **changes}
        )

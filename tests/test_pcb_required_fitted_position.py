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

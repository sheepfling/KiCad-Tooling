"""Every reviewed return via needs a nearby distinct neighbor when requested."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation
from kicad_tooling.hwrepo.pcb_return_via_models import PcbReturnViaLimits
from kicad_tooling.hwrepo.pcb_return_via_nearest_spacing import pcb_return_via_nearest_spacing

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _via() -> PcbViaObservation:
    return PcbViaObservation(
        id="d" * 64,
        net="RETURN",
        x_nm=0,
        y_nm=0,
        start_layer="F.Cu",
        end_layer="B.Cu",
        diameter_nm=800_000,
        drill_nm=300_000,
        kind="through",
        multiplicity=1,
    )


@pytest.mark.parametrize(("maximum", "status"), ((5, "PASS"), (4, "FAIL")))
def test_nearest_spacing_uses_worst_center(maximum: int, status: str) -> None:
    first = _via()
    second = first.model_copy(update={"id": "e" * 64, "x_nm": 3, "y_nm": 4})
    third = first.model_copy(update={"id": "f" * 64, "x_nm": 6, "y_nm": 8})
    result = pcb_return_via_nearest_spacing("vias", [first, second, third], maximum)
    assert result.status == status
    assert result == pcb_return_via_nearest_spacing("vias", [third, second, first], maximum)
    distant = third.model_copy(update={"x_nm": 30})
    assert pcb_return_via_nearest_spacing("vias", [first, second, distant], 5).status == "FAIL"


def test_coincident_centers_are_not_neighbors() -> None:
    first = _via()
    duplicate = first.model_copy(update={"id": "e" * 64})
    assert pcb_return_via_nearest_spacing("vias", [first, duplicate], 10).status == "NOT_RUN"


def test_inverted_spacing_limits_are_rejected() -> None:
    with pytest.raises(ValidationError, match="minimum spacing cannot exceed"):
        PcbReturnViaLimits(
            basis="Synthetic", minimum_center_spacing_nm=6, maximum_nearest_center_spacing_nm=5
        )

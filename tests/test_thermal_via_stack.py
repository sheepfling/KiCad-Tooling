"""Thermal-via requirements use canonical ordered KiCad copper layers."""

import pytest
from pydantic import ValidationError

from tests.pcb_thermal_via_support import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(
    "stack",
    (("B.Cu", "F.Cu"), ("F.Cu", "In2.Cu", "In1.Cu", "B.Cu"), ("F.Cu", "In1.Cu", "B.Cu")),
)
def test_thermal_via_stack_requires_canonical_layer_order(stack: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError, match="ordered canonical"):
        requirement(copper_stack=stack)


def test_thermal_via_accepts_canonical_four_layer_stack() -> None:
    assert requirement(copper_stack=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"))


def test_thermal_via_spacing_cannot_exceed_search_diameter() -> None:
    data = requirement(radius_um=1000).model_dump()
    with pytest.raises(ValidationError, match="search diameter"):
        type(requirement()).model_validate({**data, "minimum_via_spacing_um": 2001})
    assert type(requirement()).model_validate({**data, "minimum_via_spacing_um": 2000})


def test_direct_plane_layer_must_use_canonical_stack_spelling() -> None:
    data = requirement().model_dump()
    with pytest.raises(ValidationError, match="belong to the copper stack"):
        type(requirement()).model_validate({**data, "required_direct_plane_layers": ("f.cu",)})
    assert type(requirement()).model_validate({**data, "required_direct_plane_layers": ("F.Cu",)})

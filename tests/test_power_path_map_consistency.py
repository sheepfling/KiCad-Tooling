"""Shared components in authored power paths must have consistent identities."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_path_models import PowerPathMap
from tests.design_lint_fixtures.power_paths import power_path_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def test_shared_path_components_can_retain_the_same_assignments() -> None:
    mapping = power_path_map()
    second = mapping.paths[0].model_copy(update={"id": "second"})
    result = PowerPathMap.model_validate(
        {**mapping.model_dump(), "paths": (mapping.paths[0], second)}
    )
    assert len(result.paths) == 2


def test_shared_path_pin_cannot_have_two_nets() -> None:
    mapping = power_path_map()
    path = mapping.paths[0]
    second = path.model_copy(
        update={
            "id": "second",
            "start": path.start.model_copy(update={"net": "OTHER"}),
            "elements": (path.elements[0].model_copy(update={"side_a_net": "OTHER"}),),
        }
    )
    with pytest.raises(ValidationError, match="assign .* to different nets"):
        PowerPathMap.model_validate({**mapping.model_dump(), "paths": (path, second)})


@pytest.mark.parametrize("field", ("symbol", "footprint", "part_id", "value"))
def test_shared_component_cannot_have_conflicting_identity(field: str) -> None:
    mapping = power_path_map()
    path = mapping.paths[0]
    first = path.elements[0].model_copy(update={field: "First"})
    second = path.elements[0].model_copy(update={field: "Second"})
    with pytest.raises(ValidationError, match=f"conflicts on FB1 {field}"):
        PowerPathMap.model_validate(
            {
                **mapping.model_dump(),
                "paths": (
                    path.model_copy(update={"elements": (first,)}),
                    path.model_copy(update={"id": "second", "elements": (second,)}),
                ),
            }
        )


@pytest.mark.parametrize(
    ("first_field", "second_field", "label"),
    (
        ("side_a_function", "side_a_function", "function"),
        ("side_a_electrical_type", "side_a_electrical_type", "electrical type"),
    ),
)
def test_shared_pin_signatures_cannot_conflict(
    first_field: str, second_field: str, label: str
) -> None:
    mapping = power_path_map()
    path = mapping.paths[0]
    first = path.elements[0].model_copy(update={first_field: "First"})
    second = path.elements[0].model_copy(update={second_field: "Second"})
    with pytest.raises(ValidationError, match=f"conflicts on FB1.1 {label}"):
        PowerPathMap.model_validate(
            {
                **mapping.model_dump(),
                "paths": (
                    path.model_copy(update={"elements": (first,)}),
                    path.model_copy(update={"id": "second", "elements": (second,)}),
                ),
            }
        )


def test_shared_pin_signature_case_matches_native_comparison() -> None:
    mapping = power_path_map()
    path = mapping.paths[0]
    first = path.elements[0].model_copy(
        update={"side_a_function": "VIN", "side_a_electrical_type": "power_in"}
    )
    second = path.elements[0].model_copy(
        update={"side_a_function": "VIN", "side_a_electrical_type": "POWER_IN"}
    )
    result = PowerPathMap.model_validate(
        {
            **mapping.model_dump(),
            "paths": (
                path.model_copy(update={"elements": (first,)}),
                path.model_copy(update={"id": "second", "elements": (second,)}),
            ),
        }
    )
    assert len(result.paths) == 2


def test_shared_pin_function_case_is_significant() -> None:
    mapping = power_path_map()
    path = mapping.paths[0]
    first = path.elements[0].model_copy(update={"side_a_function": "VIN"})
    second = path.elements[0].model_copy(update={"side_a_function": "vin"})
    with pytest.raises(ValidationError, match="conflicts on FB1.1 function"):
        PowerPathMap.model_validate(
            {
                **mapping.model_dump(),
                "paths": (
                    path.model_copy(update={"elements": (first,)}),
                    path.model_copy(update={"id": "second", "elements": (second,)}),
                ),
            }
        )

"""Power path contracts require exact component and pin references."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_path_models import (
    PowerPathElementRequirement,
    PowerPathEndpointRequirement,
)
from tests.design_lint_fixtures.power_paths import power_path_map

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("pin", ["J1", "J1.1.2", "J2.1"])
def test_endpoint_rejects_nonlocal_or_incomplete_pins(pin: str) -> None:
    start = power_path_map().paths[0].start
    with pytest.raises(ValidationError, match="endpoint pin must belong"):
        PowerPathEndpointRequirement.model_validate({**start.model_dump(), "pin": pin})


@pytest.mark.parametrize("pin", ["FB1", "FB1.1.2", "FB2.1"])
def test_element_rejects_nonlocal_or_incomplete_pins(pin: str) -> None:
    element = power_path_map().paths[0].elements[0]
    with pytest.raises(ValidationError, match="component pins must belong"):
        PowerPathElementRequirement.model_validate({**element.model_dump(), "side_a_pin": pin})


def test_alphanumeric_pin_is_allowed() -> None:
    start = power_path_map().paths[0].start
    updated = PowerPathEndpointRequirement.model_validate({**start.model_dump(), "pin": "J1.A1"})
    assert updated.pin == "J1.A1"

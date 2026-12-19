"""Divider roles must name exactly one component and one pin."""

import pytest
from pydantic import ValidationError

from tests.design_lint_fixtures.signal_divider import signal_divider_map

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("pin", ("U1", "U1.2.extra", "U2.2"))
def test_receiver_requires_exact_owned_pin(pin: str) -> None:
    divider = signal_divider_map().dividers[0]
    with pytest.raises(ValidationError, match="receiver pin must belong"):
        type(divider).model_validate({**divider.model_dump(), "receiver_pin": pin})


@pytest.mark.parametrize("field", ("divider_pin", "outer_pin"))
@pytest.mark.parametrize("pin", ("R1", "R1.2.extra", "R3.2"))
def test_resistor_requires_exact_owned_pin(field: str, pin: str) -> None:
    resistor = signal_divider_map().dividers[0].upper_resistor
    with pytest.raises(ValidationError, match="pins must belong"):
        type(resistor).model_validate({**resistor.model_dump(), field: pin})


def test_alphanumeric_pin_references_are_supported() -> None:
    divider = signal_divider_map().dividers[0]
    resistor = divider.upper_resistor
    result = type(resistor).model_validate(
        {**resistor.model_dump(), "divider_pin": "R1.A1", "outer_pin": "R1.B2"}
    )
    assert result.divider_pin == "R1.A1"

"""Unknown native pin names cannot establish connector role equivalence."""

import pytest

from kicad_tooling.hwrepo.connector_identity import (
    has_meaningful_pin_function,
    pin_function_is_generic,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


@pytest.mark.parametrize("function", [None, "", "  ", "~", " ~ ", "12", "Pin_12", "PIN 12"])
def test_unknown_pin_names_are_never_meaningful(function: str | None) -> None:
    assert pin_function_is_generic(function)
    assert not has_meaningful_pin_function(function)


@pytest.mark.parametrize("function", ["GND", "VBUS", "D+", "UART_TX"])
def test_named_roles_remain_meaningful(function: str) -> None:
    assert not pin_function_is_generic(function)
    assert has_meaningful_pin_function(function)

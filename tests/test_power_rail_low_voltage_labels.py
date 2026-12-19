"""Recognize bounded low-voltage rail spellings consistently."""

from decimal import Decimal

import pytest

from kicad_tooling.hwrepo.power_rails import explicit_voltage_rail_value, negative_voltage_rail_key

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "compact,decimal,volts",
    [
        ("0V9", "0.9V", "0.9"),
        ("1V1", "1.1V", "1.1"),
        ("2V2", "2.2V", "2.2"),
        ("0V8", "0.8V", "0.8"),
        ("1V0", "1.0V", "1.0"),
        ("1V2", "1.2V", "1.2"),
        ("1V5", "1.5V", "1.5"),
        ("2V8", "2.8V", "2.8"),
    ],
)
def test_low_voltage_aliases_are_explicit(compact: str, decimal: str, volts: str) -> None:
    assert explicit_voltage_rail_value(compact) == Decimal(volts)
    assert explicit_voltage_rail_value(f"+{decimal}") == Decimal(volts)
    assert explicit_voltage_rail_value(f"-{compact}") == -Decimal(volts)
    assert negative_voltage_rail_key(f"-{decimal}") == compact
    assert explicit_voltage_rail_value(f"{compact}_AUX") is None
    assert explicit_voltage_rail_value(f"--{compact}") is None

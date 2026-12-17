"""Preserve SI case in native resistor values used by electrical checks."""

from decimal import ROUND_UP, Decimal, Inexact, localcontext

import pytest

from kicad_tooling.hwrepo.resistor_paths import resistance_decimal_ohms
from tests.test_fuse_bypass import bypass_netlist, bypass_result

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1M", "1000000"),
        ("1m", "0.001"),
        ("4M7", "4700000"),
        ("4m7", "0.0047"),
        ("4K7", "4700"),
        ("4k7", "4700"),
        ("0R2", "0.2"),
        ("0r2", "0.2"),
        ("10 MΩ", "10000000"),
        ("10 mOhm", "0.01"),
    ],
)
def test_resistor_units_preserve_case(value: str, expected: str) -> None:
    assert resistance_decimal_ohms(value) == Decimal(expected)


@pytest.mark.parametrize("value", ["1Ω0", "1kΩextra", "1MΩΩ", "1meg", "1mM"])
def test_malformed_resistor_units_are_unknown(value: str) -> None:
    assert resistance_decimal_ohms(value) is None


@pytest.mark.parametrize(("value", "status"), [("0.5m", "FAIL"), ("0.5M", "PASS")])
def test_fuse_bypass_uses_distinct_unit_scales(value: str, status: str) -> None:
    observed = bypass_netlist()
    part = observed.components["R1"].model_copy(update={"value": value})
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "R1": part},
            "nets": {"VIN": ("F1.1", "R1.1"), "FUSED": ("F1.2", "R1.2")},
        }
    )
    assert bypass_result(observed, 1).status == status


def test_resistance_parser_is_independent_of_caller_decimal_context() -> None:
    value = "1.00000000000000001k"
    expected = resistance_decimal_ohms(value)
    with localcontext() as context:
        context.prec = 2
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        assert resistance_decimal_ohms(value) == expected == Decimal("1000.00000000000001")

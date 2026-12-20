"""Bounded capacitance spellings shared by electrical lint rules."""

from __future__ import annotations

from decimal import ROUND_UP, Decimal, Inexact, localcontext

import pytest

from kicad_tooling.hwrepo.capacitance_values import parse_capacitance_pf

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("value", "expected_pf"),
    (("18 pF", 18), ("0.018 nF", 18), ("0.000018 uF", 18), ("18p", 18)),
)
def test_parser_accepts_explicit_units(value: str, expected_pf: int) -> None:
    assert parse_capacitance_pf(value) == expected_pf


@pytest.mark.parametrize("value", ("18", "Cload", "0nF", "-1uF", f"{'9' * 129}pF"))
def test_parser_rejects_ambiguous_nonpositive_or_unbounded_values(value: str) -> None:
    assert parse_capacitance_pf(value) is None


@pytest.mark.parametrize(
    ("value", "expected_pf"),
    (("4u7", 4700000), ("2n2", 2200), ("1p5", Decimal("1.5")),
     ("0µ47F", 470000), (" 3μ3F ", 3300000)),
)
def test_parser_accepts_embedded_unit_notation(value: str, expected_pf: Decimal | int) -> None:
    assert parse_capacitance_pf(value) == expected_pf


@pytest.mark.parametrize("value", ("4u7V", "4R7", "u47", "0n0", "4u7 16V"))
def test_parser_rejects_ambiguous_embedded_values(value: str) -> None:
    assert parse_capacitance_pf(value) is None


def test_parser_preserves_all_supported_digits_after_unit_scaling() -> None:
    digits = "1." + "0" * 70 + "1"
    assert parse_capacitance_pf(digits + "nF") == Decimal("1000." + "0" * 67 + "1")


def test_capacitance_parser_ignores_caller_decimal_settings() -> None:
    with localcontext() as context:
        context.prec = 2
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        assert parse_capacitance_pf("1.00000000000000001nF") == Decimal("1000.00000000000001")

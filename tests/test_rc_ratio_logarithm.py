"""Exercise RC logarithms across extreme voltage ratios and decimal contexts."""

from decimal import ROUND_DOWN, Inexact, localcontext
from fractions import Fraction

import pytest

from kicad_tooling.hwrepo.rc_ratio_logarithm import rc_ratio_logarithm

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def test_tiny_ratio_increment_survives_large_scale() -> None:
    epsilon = Fraction(1, 10**500)
    result = rc_ratio_logarithm(1 + epsilon, 1 / epsilon)
    assert float(result) == pytest.approx(1)


def test_rc_logarithm_ignores_caller_decimal_context() -> None:
    expected = rc_ratio_logarithm(Fraction(5), Fraction(7))
    with localcontext() as context:
        context.prec = 2
        context.rounding = ROUND_DOWN
        context.traps[Inexact] = True
        assert rc_ratio_logarithm(Fraction(5), Fraction(7)) == expected


@pytest.mark.parametrize("ratio", (Fraction(0), Fraction(1)))
def test_invalid_ratio_is_rejected(ratio: Fraction) -> None:
    with pytest.raises(ValueError):
        rc_ratio_logarithm(ratio, Fraction(1))

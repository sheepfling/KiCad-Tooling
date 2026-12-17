"""Exact bounded resistor-network calculations."""

from fractions import Fraction as F

import pytest

from kicad_tooling.hwrepo.resistor_network_equivalent import (
    MAX_NETWORK_NODES,
    resistor_network_equivalent,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_balanced_bridge_and_unbalanced_bridge() -> None:
    edges = (
        ("A", "X", F(1)),
        ("X", "B", F(1)),
        ("A", "Y", F(1)),
        ("Y", "B", F(1)),
        ("X", "Y", F(1)),
    )
    assert resistor_network_equivalent(edges, ("A", "B")) == F(1)
    unbalanced = (*edges[:3], ("Y", "B", F(2)), edges[4])
    assert resistor_network_equivalent(unbalanced, ("A", "B")) == F(13, 11)
    assert resistor_network_equivalent(tuple(reversed(unbalanced)), ("B", "A")) == F(13, 11)


def test_zero_ohm_collapse_and_disconnected_network() -> None:
    assert resistor_network_equivalent((("A", "X", F(0)), ("X", "B", F(0))), ("A", "B")) == 0
    assert resistor_network_equivalent((("A", "X", F(0)), ("X", "B", F(2))), ("A", "B")) == 2
    assert resistor_network_equivalent((("A", "X", F(1)), ("Y", "B", F(1))), ("A", "B")) is None
    assert resistor_network_equivalent((("A", "B", F(-1)),), ("A", "B")) is None


def test_network_size_is_bounded() -> None:
    edges = tuple((str(i), str(i + 1), F(1)) for i in range(MAX_NETWORK_NODES))
    assert resistor_network_equivalent(edges, ("0", str(MAX_NETWORK_NODES))) is None

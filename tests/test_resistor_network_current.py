"""Reviewed DC current bounds for resistor branches."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.resistor_network_current import resistor_current_upper_bounds
from kicad_tooling.hwrepo.resistor_parallel_chains import (
    parallel_chain_result,
    parallel_resistor_chains,
)
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.test_resistor_parallel_chains import branch_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def current_limits(limit: float) -> tuple[ResistorTolerance, ...]:
    return tuple(
        ResistorTolerance(
            reference=f"R{i}",
            fraction=0.1,
            basis="Synthetic",
            allowable_current_a=limit,
            current_basis="Synthetic reviewed current limit",
        )
        for i in range(1, 5)
    )


def test_series_current_uses_minimum_resistance() -> None:
    observed = branch_netlist()
    bounds = resistor_current_upper_bounds(
        observed,
        frozenset(observed.components),
        current_limits(0.7),
        1,
        ("A", "B"),
        (("R1", "R2"), ("R3", "R4")),
    )
    assert all(value == Fraction(25, 36) and within for _, value, within in bounds)


@pytest.mark.parametrize(("limit", "status"), ((0.7, "PASS"), (0.69, "NOT_RUN")))
def test_current_screen_reports_review(limit: float, status: str) -> None:
    observed = branch_netlist()
    chains = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    result, detail = parallel_chain_result(
        chains,
        0.5,
        observed=observed,
        nets=("A", "B"),
        tolerances=current_limits(limit),
        maximum_terminal_voltage_v=1,
    )
    assert result == status
    assert "R1 upper 0.694444 A" in detail


def test_shared_network_uses_full_voltage_and_requires_passive_nodes() -> None:
    observed = branch_netlist()
    bounds = resistor_current_upper_bounds(
        observed, frozenset(observed.components), current_limits(1), 1, ("A", "B")
    )
    assert all(value == Fraction(25, 18) and not within for _, value, within in bounds)
    driven = observed.model_copy(
        update={"nets": {**observed.nets, "X": (*observed.nets["X"], "U1.1")}}
    )
    assert all(
        value is None and not within
        for _, value, within in resistor_current_upper_bounds(
            driven, frozenset(observed.components), current_limits(2), 1, ("A", "B")
        )
    )


def test_current_allowance_requires_basis() -> None:
    with pytest.raises(ValidationError, match="current allowance"):
        ResistorTolerance(reference="R1", fraction=0, basis="Synthetic", allowable_current_a=1)

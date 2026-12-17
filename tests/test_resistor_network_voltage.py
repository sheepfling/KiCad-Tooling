"""Working-voltage screens for reviewed passive resistor networks."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.resistor_network_voltage import resistor_voltage_upper_bounds
from kicad_tooling.hwrepo.resistor_parallel_chains import (
    parallel_chain_result,
    parallel_resistor_chains,
)
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.test_resistor_parallel_chains import branch_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def voltage_limits(limit: float) -> tuple[ResistorTolerance, ...]:
    return tuple(
        ResistorTolerance(
            reference=f"R{i}",
            fraction=0.1,
            basis="Synthetic",
            allowable_power_w=10,
            power_basis="Synthetic",
            allowable_voltage_v=limit,
            voltage_basis="Synthetic working voltage",
        )
        for i in range(1, 5)
    )


def test_series_voltage_bound_uses_opposite_tolerance_extremes() -> None:
    observed = branch_netlist()
    bounds = resistor_voltage_upper_bounds(
        observed,
        frozenset(observed.components),
        voltage_limits(0.55),
        1,
        ("A", "B"),
        (("R1", "R2"), ("R3", "R4")),
    )
    assert all(value == Fraction(11, 20) and within for _, value, within in bounds)


@pytest.mark.parametrize(("limit", "status"), ((0.55, "PASS"), (0.54, "NOT_RUN")))
def test_voltage_limit_reaches_parallel_screen(limit: float, status: str) -> None:
    observed = branch_netlist()
    chains = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    result, detail = parallel_chain_result(
        chains,
        0.5,
        observed=observed,
        nets=("A", "B"),
        tolerances=voltage_limits(limit),
        maximum_terminal_voltage_v=1,
    )
    assert result == status
    if status == "NOT_RUN":
        assert "voltage bounds" in detail


def test_shared_branches_use_full_voltage() -> None:
    observed = branch_netlist()
    bounds = resistor_voltage_upper_bounds(
        observed, frozenset(observed.components), voltage_limits(0.6), 1, ("A", "B")
    )
    assert all(value == 1 and not within for _, value, within in bounds)


def test_missing_voltage_basis_is_rejected() -> None:
    with pytest.raises(ValidationError, match="voltage allowance"):
        ResistorTolerance(reference="R1", fraction=0, basis="Synthetic", allowable_voltage_v=1)


def test_partial_voltage_coverage_requires_review() -> None:
    observed = branch_netlist()
    limits = voltage_limits(1)
    limits = (
        limits[0].model_copy(update={"allowable_voltage_v": None, "voltage_basis": None}),
        *limits[1:],
    )
    bounds = resistor_voltage_upper_bounds(
        observed, frozenset(observed.components), limits, 1, ("A", "B")
    )
    assert bounds[0] == ("R1", None, False)


def test_voltage_only_screen_does_not_require_power_ratings() -> None:
    observed = branch_netlist()
    chains = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    limits = tuple(
        item.model_copy(update={"allowable_power_w": None, "power_basis": None})
        for item in voltage_limits(0.55)
    )
    status, _ = parallel_chain_result(
        chains,
        0.5,
        observed=observed,
        nets=("A", "B"),
        tolerances=limits,
        maximum_terminal_voltage_v=1,
    )
    assert status == "PASS"


def test_stress_limits_without_terminal_voltage_require_review() -> None:
    observed = branch_netlist()
    chains = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    status, detail = parallel_chain_result(
        chains, 0.5, observed=observed, nets=("A", "B"), tolerances=voltage_limits(1)
    )
    assert status == "NOT_RUN"
    assert "terminal voltage" in detail

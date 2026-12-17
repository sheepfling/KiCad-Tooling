"""Evidence for bounded resistor stress comparisons."""

from fractions import Fraction

import pytest

from kicad_tooling.hwrepo.resistor_parallel_chains import (
    parallel_chain_result,
    parallel_resistor_chains,
)
from kicad_tooling.hwrepo.resistor_stress_reporting import resistor_stress_summary
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.test_resistor_network_voltage import voltage_limits
from tests.test_resistor_parallel_chains import branch_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_success_reports_bounds_and_allowances() -> None:
    observed = branch_netlist()
    chains = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    status, detail = parallel_chain_result(
        chains,
        0.5,
        observed=observed,
        nets=("A", "B"),
        tolerances=voltage_limits(0.55),
        maximum_terminal_voltage_v=1,
    )
    assert status == "PASS"
    assert "DC voltage bounds" in detail
    assert "R1 upper 0.55 V, allowance 0.55 V" in detail
    assert "DC power bounds" in detail
    assert "R1 upper 0.347222 W, allowance 10 W" in detail


def test_review_reports_exceeded_limit() -> None:
    observed = branch_netlist()
    chains = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    status, detail = parallel_chain_result(
        chains,
        0.5,
        observed=observed,
        nets=("A", "B"),
        tolerances=voltage_limits(0.5),
        maximum_terminal_voltage_v=1,
    )
    assert status == "NOT_RUN"
    assert "R1 upper 0.55 V, allowance 0.5 V" in detail


def test_missing_bound_is_explicit() -> None:
    limits = (ResistorTolerance(reference="R1", fraction=0, basis="Synthetic"),)
    assert (
        resistor_stress_summary(
            (("R1", None, False), ("R2", Fraction(1), False)), limits, quantity="power"
        )
        == "DC power bounds [R1 upper unresolved, allowance missing; R2 upper 1 W, allowance missing]"
    )
    with pytest.raises(ValueError, match="quantity"):
        resistor_stress_summary((), limits, quantity="unknown")


def test_all_requested_stress_issues_are_reported() -> None:
    observed = branch_netlist()
    chains = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    limits = tuple(
        item.model_copy(
            update={
                "allowable_current_a": 0.01,
                "current_basis": "Synthetic",
                "allowable_voltage_v": 0.01,
                "allowable_power_w": 0.01,
            }
        )
        for item in voltage_limits(1)
    )
    status, detail = parallel_chain_result(
        chains,
        0.5,
        observed=observed,
        nets=("A", "B"),
        tolerances=limits,
        maximum_terminal_voltage_v=1,
    )
    assert status == "NOT_RUN"
    for quantity in ("current", "voltage", "power"):
        assert f"{quantity} bounds need review" in detail
        assert f"DC {quantity} bounds" in detail


def test_large_exact_bound_remains_reportable() -> None:
    limits = (ResistorTolerance(reference="R1", fraction=0, basis="Synthetic"),)
    detail = resistor_stress_summary(
        (("R1", Fraction(10) ** 400, False),), limits, quantity="power"
    )
    assert "R1 upper beyond report range W" in detail

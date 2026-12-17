"""Conservative resistor power bounds under reviewed terminal stress."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.resistor_network_power import resistor_power_upper_bounds
from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
from tests.test_resistor_parallel_chains import branch_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_full_terminal_voltage_bound_and_missing_rating() -> None:
    observed = branch_netlist()
    limits = (
        ResistorTolerance(
            reference="R1",
            fraction=0.1,
            basis="Synthetic",
            allowable_power_w=2,
            power_basis="Synthetic derated",
        ),
        ResistorTolerance(
            reference="R2",
            fraction=0,
            basis="Synthetic",
            allowable_power_w=1,
            power_basis="Synthetic derated",
        ),
    )
    assert resistor_power_upper_bounds(observed, frozenset({"R1", "R2", "R3"}), limits, 1) == (
        ("R1", Fraction(25, 18), True),
        ("R2", Fraction(5, 4), False),
        ("R3", None, False),
    )


def test_power_allowance_requires_basis() -> None:
    with pytest.raises(ValidationError, match="power allowance"):
        ResistorTolerance(reference="R1", fraction=0, basis="Synthetic", allowable_power_w=1)


def test_power_bound_is_an_optional_review_gate() -> None:
    from kicad_tooling.hwrepo.resistor_parallel_chains import (
        parallel_chain_result,
        parallel_resistor_chains,
    )

    observed = branch_netlist()
    result = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    for allowance, expected in ((2, "PASS"), (1, "NOT_RUN")):
        limits = tuple(
            ResistorTolerance(
                reference=ref,
                fraction=0,
                basis="Synthetic",
                allowable_power_w=allowance,
                power_basis="Synthetic derated",
            )
            for ref in observed.components
        )
        status, _ = parallel_chain_result(
            result,
            0.5,
            observed=observed,
            nets=("A", "B"),
            tolerances=limits,
            maximum_terminal_voltage_v=1,
        )
        assert status == expected


def test_voltage_requires_explicit_basis_and_individual_limits() -> None:
    from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen

    with pytest.raises(ValidationError, match="requires a basis"):
        FuseBypassScreen(maximum_resistance_ohm=1, basis="Synthetic", maximum_terminal_voltage_v=1)
    with pytest.raises(ValidationError, match="individual parallel"):
        FuseBypassScreen(
            maximum_resistance_ohm=1,
            basis="Synthetic",
            maximum_terminal_voltage_v=1,
            terminal_voltage_basis="Synthetic",
        )


def test_zero_resistance_power_bound_requires_review() -> None:
    observed = branch_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": "0R"}),
            }
        }
    )
    limits = (
        ResistorTolerance(
            reference="R1",
            fraction=0,
            basis="Synthetic",
            allowable_power_w=1,
            power_basis="Synthetic",
        ),
    )
    assert resistor_power_upper_bounds(observed, frozenset({"R1"}), limits, 1) == (
        ("R1", None, False),
    )

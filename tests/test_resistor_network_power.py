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
    assert resistor_power_upper_bounds(
        observed, frozenset({"R1", "R2", "R3", "R4"}), limits, 1, ("A", "B")
    ) == (
        ("R1", Fraction(25, 18), True),
        ("R2", Fraction(5, 4), False),
        ("R3", None, False),
        ("R4", None, False),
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
    for allowance, expected in ((0.4, "PASS"), (0.3, "NOT_RUN")):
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
    assert resistor_power_upper_bounds(observed, frozenset({"R1"}), limits, 1, ("A", "B")) == (
        ("R1", None, False),
    )


def test_power_path_voltage_bound_is_bound_to_contract() -> None:
    from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
    from kicad_tooling.hwrepo.power_path_resistive_bypass import low_resistance_bypass_issues
    from tests.test_power_path_resistive_bypass import resistive_map

    original = resistive_map()
    raw = original.model_dump()
    raw["paths"][0].update(
        low_resistance_bypass_parallel_chains=True,
        low_resistance_bypass_max_parts=2,
        low_resistance_bypass_max_ohms=0.5,
        low_resistance_bypass_resistor_tolerances=tuple(
            {
                "reference": f"R{i}",
                "fraction": 0,
                "basis": "Synthetic",
                "allowable_power_w": 1,
                "power_basis": "Synthetic derated",
            }
            for i in range(1, 5)
        ),
        low_resistance_bypass_max_terminal_voltage_v=2,
        low_resistance_bypass_voltage_basis="Synthetic",
    )
    mapping = PowerPathMap.model_validate(raw)
    assert power_path_map_sha256(original) != power_path_map_sha256(mapping)
    observed = branch_netlist().model_copy(
        update={
            "nets": {
                "VIN": ("R1.1", "R3.1"),
                "X": ("R1.2", "R2.1"),
                "Y": ("R3.2", "R4.1"),
                "VLOAD": ("R2.2", "R4.2"),
            }
        }
    )
    assert any(
        "power bounds" in issue
        for issue in low_resistance_bypass_issues(mapping.paths[0], observed)
    )


@pytest.mark.parametrize("surface", ("fuse", "capacitor"))
def test_power_bound_reaches_each_component_screen(surface: str) -> None:
    from kicad_tooling.hwrepo.capacitor_resistive_bypass import capacitor_resistive_bypass_check
    from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
    from kicad_tooling.hwrepo.fuse_bypass import parallel_fuse_chain_check
    from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen

    observed = branch_netlist()
    limits = tuple(
        ResistorTolerance(
            reference=ref,
            fraction=0,
            basis="Synthetic",
            allowable_power_w=1,
            power_basis="Synthetic derated",
        )
        for ref in observed.components
    )
    options = {
        "maximum_parts": 2,
        "maximum_resistance_ohm": 0.5,
        "basis": "Synthetic",
        "include_parallel_chains": True,
        "resistor_tolerances": limits,
        "maximum_terminal_voltage_v": 2,
        "terminal_voltage_basis": "Synthetic",
    }
    if surface == "fuse":
        check = parallel_fuse_chain_check(
            observed, ("A", "B"), FuseBypassScreen.model_validate(options), frozenset(), "fuse"
        )
    else:
        check = capacitor_resistive_bypass_check(
            observed,
            "cap",
            "bypass",
            ("A", "B"),
            CapacitorResistiveBypass.model_validate(options),
            frozenset(),
            True,
        )
    assert check.status == "NOT_RUN"
    assert "power bounds" in check.detail


def test_unreviewed_internal_connection_requires_power_review() -> None:
    from kicad_tooling.hwrepo.resistor_network_power import passive_internal_nodes

    observed = branch_netlist()
    references = frozenset(observed.components)
    assert passive_internal_nodes(observed, references, ("A", "B"))
    observed = observed.model_copy(
        update={"nets": {**observed.nets, "X": (*observed.nets["X"], "U1.1")}}
    )
    assert not passive_internal_nodes(observed, references, ("A", "B"))
    limits = tuple(
        ResistorTolerance(
            reference=ref,
            fraction=0,
            basis="Synthetic",
            allowable_power_w=100,
            power_basis="Synthetic",
        )
        for ref in references
    )
    assert all(
        value is None and not within
        for _, value, within in resistor_power_upper_bounds(
            observed, references, limits, 1, ("A", "B")
        )
    )


def test_independent_series_power_is_tighter_than_full_voltage() -> None:
    observed = branch_netlist()
    limits = tuple(
        ResistorTolerance(
            reference=ref,
            fraction=0,
            basis="Synthetic",
            allowable_power_w=0.4,
            power_basis="Synthetic",
        )
        for ref in observed.components
    )
    bounds = resistor_power_upper_bounds(
        observed,
        frozenset(observed.components),
        limits,
        1,
        ("A", "B"),
        (("R1", "R2"), ("R3", "R4")),
    )
    assert all(power == Fraction(5, 16) and within for _, power, within in bounds)


def test_overlapping_branches_keep_conservative_power_bound() -> None:
    observed = branch_netlist()
    limits = tuple(
        ResistorTolerance(
            reference=ref,
            fraction=0,
            basis="Synthetic",
            allowable_power_w=1,
            power_basis="Synthetic",
        )
        for ref in observed.components
    )
    bounds = resistor_power_upper_bounds(
        observed,
        frozenset(observed.components),
        limits,
        1,
        ("A", "B"),
        (("R1", "R2"), ("R1", "R3", "R4")),
    )
    assert {ref: power for ref, power, _ in bounds}["R1"] == Fraction(5, 4)

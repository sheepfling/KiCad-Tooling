"""Bounded parallel series branches and ambiguous shared junctions."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_resistive_bypass import capacitor_resistive_bypass_check
from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.resistor_parallel_chains import (
    parallel_chain_result,
    parallel_resistor_chains,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def branch_netlist() -> NetlistContract:
    refs = ("R1", "R2", "R3", "R4")
    return NetlistContract(
        components={ref: ComponentContract(value="0.8", footprint="Synthetic:R") for ref in refs},
        component_symbols={ref: "Device:R" for ref in refs},
        component_pin_numbers={ref: ("1", "2") for ref in refs},
        nets={
            "A": ("R1.1", "R3.1"),
            "X": ("R1.2", "R2.1"),
            "Y": ("R3.2", "R4.1"),
            "B": ("R2.2", "R4.2"),
        },
    )


def test_independent_series_branches_combine_exactly() -> None:
    result = parallel_resistor_chains(branch_netlist(), ("A", "B"), 2, frozenset())
    assert result.resistance == Fraction(4, 5)
    assert result.branches == (("R1", "R2"), ("R3", "R4"))
    assert parallel_chain_result(result, 1)[0] == "FAIL"
    assert parallel_chain_result(result, 0.79)[0] == "PASS"


def test_shared_junction_cannot_double_count_paths() -> None:
    observed = branch_netlist().model_copy(
        update={
            "nets": {
                "A": ("R1.1", "R3.1"),
                "X": ("R1.2", "R2.1", "R3.2", "R4.1"),
                "B": ("R2.2", "R4.2"),
            }
        }
    )
    result = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    assert result.resistance == Fraction(4, 5)
    assert "X" in result.shared_junctions
    assert parallel_chain_result(result, 1)[0] == "FAIL"


def test_unknown_branch_cannot_establish_pass() -> None:
    observed = branch_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R4": observed.components["R4"].model_copy(update={"value": "unknown"}),
            }
        }
    )
    result = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    assert result.resistance == Fraction(8, 5)
    assert parallel_chain_result(result, 1)[0] == "NOT_RUN"
    assert parallel_chain_result(result, 2)[0] == "FAIL"


def test_capacitor_screen_uses_parallel_branches() -> None:
    screen = CapacitorResistiveBypass(
        maximum_parts=2, maximum_resistance_ohm=1, basis="Synthetic", include_parallel_chains=True
    )
    check = capacitor_resistive_bypass_check(
        branch_netlist(), "test", "bypass", ("A", "B"), screen, frozenset(), True
    )
    assert check.status == "FAIL"
    assert "0.8 ohm" in check.detail


@pytest.mark.parametrize("model", [CapacitorResistiveBypass, FuseBypassScreen])
def test_parallel_chain_configuration_is_explicit(model) -> None:
    with pytest.raises(ValidationError, match="two or more parts"):
        model(maximum_resistance_ohm=1, basis="Synthetic", include_parallel_chains=True)
    with pytest.raises(ValidationError, match="maximum_parts=1|two or more parts"):
        model(
            maximum_parts=2,
            maximum_resistance_ohm=1,
            basis="Synthetic",
            include_parallel_chains=True,
            include_parallel_direct=True,
        )
    assert (
        "include_parallel_chains"
        not in model(maximum_resistance_ohm=1, basis="Synthetic").model_dump()
    )


def test_fuse_screen_uses_parallel_branches() -> None:
    from kicad_tooling.hwrepo.fuse_bypass import parallel_fuse_chain_check

    screen = FuseBypassScreen(
        maximum_parts=2, maximum_resistance_ohm=1, basis="Synthetic", include_parallel_chains=True
    )
    check = parallel_fuse_chain_check(branch_netlist(), ("A", "B"), screen, frozenset(), "fuse")
    assert check.status == "FAIL"
    assert "0.8 ohm" in check.detail


def test_power_path_chain_configuration_and_digest() -> None:
    from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
    from tests.test_power_path_resistive_bypass import resistive_map

    mapping = resistive_map()
    raw = mapping.model_dump()
    raw["paths"][0]["low_resistance_bypass_parallel_chains"] = True
    with pytest.raises(ValidationError, match="Parallel chains"):
        PowerPathMap.model_validate(raw)
    raw["paths"][0]["low_resistance_bypass_max_parts"] = 2
    parallel = PowerPathMap.model_validate(raw)
    assert power_path_map_sha256(mapping) != power_path_map_sha256(parallel)


def test_power_path_parallel_branches_are_reported() -> None:
    from kicad_tooling.hwrepo.power_path_resistive_bypass import low_resistance_bypass_issues
    from tests.test_power_path_resistive_bypass import resistive_map

    path = (
        resistive_map()
        .paths[0]
        .model_copy(
            update={
                "low_resistance_bypass_parallel_chains": True,
                "low_resistance_bypass_max_parts": 2,
                "low_resistance_bypass_max_ohms": 1,
            }
        )
    )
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
    assert any("0.8 ohm" in issue for issue in low_resistance_bypass_issues(path, observed))


def test_unbalanced_bridge_uses_network_equivalent() -> None:
    observed = branch_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                **{
                    ref: observed.components["R1"].model_copy(update={"value": "1"})
                    for ref in ("R1", "R2", "R3", "R4", "R5")
                },
                "R4": observed.components["R4"].model_copy(update={"value": "2"}),
            },
            "component_symbols": {**observed.component_symbols, "R5": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R5": ("1", "2")},
            "nets": {
                "A": ("R1.1", "R3.1"),
                "X": ("R1.2", "R2.1", "R5.1"),
                "Y": ("R3.2", "R4.1", "R5.2"),
                "B": ("R2.2", "R4.2"),
            },
        }
    )
    result = parallel_resistor_chains(observed, ("A", "B"), 3, frozenset())
    assert result.resistance == Fraction(13, 11)
    assert parallel_chain_result(result, 1)[0] == "PASS"
    assert parallel_chain_result(result, 1.2)[0] == "FAIL"


def test_search_budget_exhaustion_cannot_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "kicad_tooling.hwrepo.resistor_parallel_chains.MAX_RESISTOR_SEARCH_STEPS", 1
    )
    result = parallel_resistor_chains(branch_netlist(), ("A", "B"), 2, frozenset())
    assert result.search_limit_reached
    assert parallel_chain_result(result, 0)[0] == "NOT_RUN"

"""Synthetic CAN split-termination fault and control cases."""

import pytest

from kicad_tooling.hwrepo.can_split_termination import has_split_can_termination
from kicad_tooling.hwrepo.can_termination_heuristics import can_buses_without_local_termination
from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract
from tests.design_lint_fixtures import can_netlist

RULE_ID = "bus.can_missing_termination"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def split_source(
    *, value: str = "60R", dnp: tuple[str, ...] = (), symbol: str = "Device:R"
) -> NetlistContract:
    base = can_netlist()
    return base.model_copy(
        update={
            "components": {
                **base.components,
                "R1": ComponentContract(value="60R", footprint="Synthetic:R"),
                "R2": ComponentContract(value=value, footprint="Synthetic:R"),
            },
            "component_symbols": {**base.component_symbols, "R1": "Device:R", "R2": symbol},
            "component_pin_numbers": {"U1": ("1", "2"), "R1": ("1", "2"), "R2": ("1", "2")},
            "nets": {
                "CAN_HIGH": ("U1.1", "R1.1"),
                "MID": ("R1.2", "R2.1"),
                "CAN_LOW": ("U1.2", "R2.2"),
            },
            "dnp_components": dnp,
        }
    )


def test_split_termination_requires_fitted_known_two_leg_path() -> None:
    for source in (
        split_source(dnp=("R2",)),
        split_source(value="unknown"),
        split_source(value="20R"),
        split_source(symbol="Synthetic:NotResistor"),
    ):
        assert not has_split_can_termination(source, "CAN_HIGH", "CAN_LOW")
        assert len(can_buses_without_local_termination(source)) == 1


def test_split_termination_suppresses_direct_only_gap() -> None:
    for value in ("48R", "60R", "72R"):
        source = split_source(value=value)
        assert has_split_can_termination(source, "CAN_HIGH", "CAN_LOW")
        assert not can_buses_without_local_termination(source)


def test_split_midpoint_with_unrelated_load_is_not_credited() -> None:
    source = split_source()
    branched = source.model_copy(
        update={"nets": {**source.nets, "MID": (*source.nets["MID"], "U2.1")}}
    )
    assert not has_split_can_termination(branched, "CAN_HIGH", "CAN_LOW")
    capacitor = source.model_copy(
        update={
            "nets": {**source.nets, "MID": (*source.nets["MID"], "C1.1"), "GND": ("C1.2",)},
            "component_symbols": {**source.component_symbols, "C1": "Device:C"},
            "components": {
                **source.components,
                "C1": ComponentContract(value="100pF", footprint="Synthetic:C"),
            },
            "component_pin_numbers": {**source.component_pin_numbers, "C1": ("1", "2")},
        }
    )
    assert has_split_can_termination(capacitor, "CAN_HIGH", "CAN_LOW")


@pytest.mark.parametrize("fault", ("dnp", "open", "extra-pin", "ambiguous-symbol", "ambiguous-net"))
def test_midpoint_capacitor_requires_complete_unambiguous_native_evidence(fault: str) -> None:
    source = split_source()
    source = source.model_copy(
        update={
            "component_symbols": {**source.component_symbols, "C1": "Device:C"},
            "components": {
                **source.components,
                "C1": ComponentContract(value="100pF", footprint="Synthetic:C"),
            },
            "component_pin_numbers": {**source.component_pin_numbers, "C1": ("1", "2")},
            "nets": {**source.nets, "MID": (*source.nets["MID"], "C1.1"), "GND": ("C1.2",)},
        }
    )
    assert has_split_can_termination(source, "CAN_HIGH", "CAN_LOW")
    if fault == "dnp":
        source = source.model_copy(update={"dnp_components": ("C1",)})
    elif fault == "open":
        source = source.model_copy(update={"unconnected_nets": {"OPEN": ("C1.2",)}})
    elif fault == "extra-pin":
        source = source.model_copy(
            update={
                "component_pin_numbers": {**source.component_pin_numbers, "C1": ("1", "2", "3")}
            }
        )
    elif fault == "ambiguous-symbol":
        source = source.model_copy(
            update={"component_symbols": {**source.component_symbols, "c1": "Device:C"}}
        )
    else:
        source = source.model_copy(update={"nets": {**source.nets, "OTHER": ("C1.2",)}})
    assert not has_split_can_termination(source, "CAN_HIGH", "CAN_LOW")


def test_nonresistor_symbol_does_not_supply_direct_can_termination() -> None:
    source = split_source()
    source = source.model_copy(
        update={
            "nets": {"CAN_HIGH": ("U1.1", "R1.1"), "CAN_LOW": ("U1.2", "R1.2")},
            "components": {
                **source.components,
                "R1": ComponentContract(value="120R", footprint="Synthetic:R"),
            },
            "component_symbols": {**source.component_symbols, "R1": "Device:C"},
        }
    )
    assert len(can_buses_without_local_termination(source)) == 1
    valid = source.model_copy(
        update={"component_symbols": {**source.component_symbols, "R1": "Device:R"}}
    )
    assert not can_buses_without_local_termination(valid)

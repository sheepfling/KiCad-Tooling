"""Native source anchors require fitted, inventoried, unambiguous outputs."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.power_pin_paths import power_inputs_without_supported_source_paths
from tests.design_lint_fixtures.power_input_paths import external_source_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="power.input_without_supported_source_path"),
]


@pytest.mark.parametrize("inventory", (None, (), ("2",), ("1", "1")))
def test_missing_or_ambiguous_source_inventory_cannot_anchor(
    inventory: tuple[str, ...] | None,
) -> None:
    source = external_source_netlist(power_out=True)
    inventories = dict(source.component_pin_numbers)
    if inventory is None:
        del inventories["J1"]
    else:
        inventories["J1"] = inventory
    observed = source.model_copy(update={"component_pin_numbers": inventories})
    assert [gap.net for gap in power_inputs_without_supported_source_paths(observed)] == ["VLOAD"]


def test_conflicting_source_assignment_cannot_anchor() -> None:
    source = external_source_netlist(power_out=True)
    observed = source.model_copy(update={"nets": {**source.nets, "OTHER": ("j1.1",)}})
    assert [gap.net for gap in power_inputs_without_supported_source_paths(observed)] == ["VLOAD"]


def test_absent_source_component_cannot_anchor() -> None:
    source = external_source_netlist(power_out=True)
    components = dict(source.components)
    del components["J1"]
    observed = source.model_copy(update={"components": components})
    assert [gap.net for gap in power_inputs_without_supported_source_paths(observed)] == ["VLOAD"]


def test_fitted_inventoried_source_is_control() -> None:
    assert not power_inputs_without_supported_source_paths(external_source_netlist(power_out=True))


def test_source_inventory_reference_case_and_order_are_stable() -> None:
    source = external_source_netlist(power_out=True)
    observed = source.model_copy(
        update={"component_pin_numbers": {**source.component_pin_numbers, "J1": ("2", "1")}}
    )
    assert power_inputs_without_supported_source_paths(observed) == (
        power_inputs_without_supported_source_paths(source)
    )


@pytest.mark.parametrize("kind", ["repeated", "spelling", "open"])
def test_unreliable_output_cannot_anchor(kind: str) -> None:
    source = external_source_netlist(power_out=True)
    if kind == "repeated":
        net = next(net for net, pins in source.nets.items() if "J1.1" in pins)
        source = source.model_copy(
            update={"nets": {**source.nets, net: (*source.nets[net], "J1.1")}}
        )
    elif kind == "spelling":
        source = source.model_copy(
            update={"pin_functions": {**source.pin_functions, "j1.1": "OUT"}}
        )
    else:
        source = source.model_copy(update={"unconnected_nets": {"open": ("J1.1",)}})
    assert [gap.net for gap in power_inputs_without_supported_source_paths(source)] == ["VLOAD"]


@pytest.mark.parametrize("kind", ["missing_component", "missing_pin", "duplicate_pin"])
def test_uninventoried_input_cannot_establish_gap(kind: str) -> None:
    from tests.design_lint_fixtures.power_input_paths import source_path_netlist

    source = source_path_netlist(source_present=False)
    assert power_inputs_without_supported_source_paths(source)
    if kind == "missing_component":
        source = source.model_copy(
            update={
                "components": {ref: item for ref, item in source.components.items() if ref != "U2"}
            }
        )
    else:
        inventory = ("2",) if kind == "missing_pin" else ("1", "1")
        source = source.model_copy(
            update={"component_pin_numbers": {**source.component_pin_numbers, "U2": inventory}}
        )
    assert not power_inputs_without_supported_source_paths(source)


def test_no_connect_series_pin_cannot_bridge_source_path() -> None:
    from tests.design_lint_fixtures.power_input_paths import source_path_netlist

    source = source_path_netlist()
    assert not power_inputs_without_supported_source_paths(source)
    observed = source.model_copy(
        update={"pin_electrical_types": {**source.pin_electrical_types, "FB1.1": "no_connect"}}
    )
    assert [gap.net for gap in power_inputs_without_supported_source_paths(observed)] == ["VLOAD"]


@pytest.mark.parametrize(
    "kind", ["dnp", "missing_inventory", "missing_component", "no_connect", "repeated"]
)
def test_unreliable_return_function_cannot_classify_net(kind: str) -> None:
    from kicad_tooling.hwrepo.power_pin_paths import power_path_return_net_names

    source = external_source_netlist(power_out=True)
    source = source.model_copy(
        update={
            "nets": {"LOCAL": ("J1.1",)},
            "pin_functions": {"J1.1": "GND"},
        }
    )
    assert "LOCAL" in power_path_return_net_names(source, frozenset())
    if kind == "dnp":
        source = source.model_copy(update={"dnp_components": ("J1",)})
    elif kind == "missing_inventory":
        source = source.model_copy(update={"component_pin_numbers": {}})
    elif kind == "missing_component":
        source = source.model_copy(update={"components": {}})
    elif kind == "no_connect":
        source = source.model_copy(update={"pin_electrical_types": {"J1.1": "no_connect"}})
    else:
        source = source.model_copy(update={"nets": {"LOCAL": ("J1.1", "J1.1")}})
    assert not "LOCAL" in power_path_return_net_names(source, frozenset())


@pytest.mark.parametrize("kind", ["diode", "jumper"])
def test_extra_native_contact_invalidates_path_component(kind: str) -> None:
    from tests.design_lint_fixtures.power_input_paths import (
        series_diode_netlist,
        series_jumper_netlist,
    )

    source = series_diode_netlist() if kind == "diode" else series_jumper_netlist()
    assert not power_inputs_without_supported_source_paths(source)
    reference = next(ref for ref in source.component_pin_numbers if ref in ("D1", "JP1"))
    observed = source.model_copy(update={"nets": {**source.nets, "OTHER": (f"{reference}.9",)}})
    assert power_inputs_without_supported_source_paths(observed)


def test_duplicate_component_spelling_cannot_establish_native_assignment() -> None:
    from kicad_tooling.hwrepo.native_pin_evidence import reliable_native_pin_assignments

    source = external_source_netlist(power_out=True)
    duplicate = source.model_copy(
        update={"components": {**source.components, "j1": source.components["J1"]}}
    )
    assert "j1.1" in reliable_native_pin_assignments(source)
    assert "j1.1" not in reliable_native_pin_assignments(duplicate)

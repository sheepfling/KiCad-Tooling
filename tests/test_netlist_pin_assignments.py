"""Regressions for shared deterministic reverse pin/net projection."""

from __future__ import annotations

from collections.abc import MutableMapping
from dataclasses import FrozenInstanceError
from types import MappingProxyType
from typing import cast, get_type_hints

import pytest

from kicad_tooling.hwrepo.models import NetlistContract
from kicad_tooling.hwrepo.netlist_pin_assignments import (
    NetlistCasefoldedNetPinIndex,
    NetlistCasefoldedNetPinKeyIndex,
    NetlistExactPinNetIndex,
    NetlistObservedPinNumbersByReference,
    NetlistPinAdjacencyIndex,
    NetlistPinElectricalTypeIndex,
    NetlistPinEvidenceIndex,
    NetlistPinFunctionIndex,
    NetlistPinKeySet,
    NetlistPinNativeElectricalTypeIndex,
    NetlistPinNetAssignmentsByPin,
    NetlistPinNetIndex,
    netlist_casefolded_net_pin_index,
    netlist_exact_pin_net_index,
    netlist_observed_pin_numbers_by_reference,
    netlist_pin_adjacency_index,
    netlist_pin_electrical_type_index,
    netlist_pin_evidence_index,
    netlist_pin_function_index,
    netlist_pin_inventory_contains,
    netlist_pin_native_electrical_type_index,
    netlist_pin_net_assignments,
    netlist_pin_net_index,
    netlist_pin_nets_casefold_sorted,
    netlist_pin_nets_sorted,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def test_pin_net_index_api_uses_its_named_read_only_contract() -> None:
    assert get_type_hints(netlist_pin_net_index)["return"] == NetlistPinNetIndex


def test_pin_function_index_preserves_native_text_and_casefold_collision_order() -> None:
    observed = NetlistContract(
        components={},
        nets={},
        pin_functions={"U1.1": "Power input", "u1.1": "Passive", "J2.3": "Power input"},
    )

    index = netlist_pin_function_index(observed)
    assert get_type_hints(netlist_pin_function_index)["return"] == NetlistPinFunctionIndex
    assert index == {"u1.1": "Passive", "j2.3": "Power input"}
    assert isinstance(index, MappingProxyType)
    with pytest.raises(TypeError):
        index["u2.1"] = "input"  # type: ignore[index]


@pytest.mark.interface_lint
def test_pin_electrical_type_index_casefolds_keys_and_values_read_only() -> None:
    observed = NetlistContract(
        components={},
        nets={},
        pin_electrical_types={"U1.1": "POWER_IN", "u1.1": "Passive", "C2.3": "Input"},
    )

    index = netlist_pin_electrical_type_index(observed)
    assert get_type_hints(netlist_pin_electrical_type_index)["return"] == (
        NetlistPinElectricalTypeIndex
    )
    assert index == {"u1.1": "passive", "c2.3": "input"}
    assert isinstance(index, MappingProxyType)
    with pytest.raises(TypeError):
        index["u2.1"] = "output"  # type: ignore[index]


@pytest.mark.connector_lint
def test_native_pin_electrical_type_index_preserves_exact_values_read_only() -> None:
    observed = NetlistContract(
        components={},
        nets={},
        pin_electrical_types={"U1.1": "POWER_IN", "u1.1": " passive ", "C2.3": "Input"},
    )

    index = netlist_pin_native_electrical_type_index(observed)
    assert get_type_hints(netlist_pin_native_electrical_type_index)["return"] == (
        NetlistPinNativeElectricalTypeIndex
    )
    assert index == {"u1.1": "passive", "c2.3": "Input"}
    assert index["u1.1"] == observed.pin_electrical_types["u1.1"]
    assert isinstance(index, MappingProxyType)
    with pytest.raises(TypeError):
        index["u2.1"] = "output"  # type: ignore[index]


def test_exact_pin_index_api_uses_its_named_read_only_contract() -> None:
    assert get_type_hints(netlist_exact_pin_net_index)["return"] == NetlistExactPinNetIndex


def test_casefolded_net_index_combines_native_name_variants_read_only() -> None:
    observed = NetlistContract(
        components={},
        nets={"ETH_MDC": ("U1.5",), "eth_mdc": ("U1.6", "U1.5")},
    )

    index = netlist_casefolded_net_pin_index(observed)
    assert get_type_hints(netlist_casefolded_net_pin_index)["return"] == (
        NetlistCasefoldedNetPinIndex
    )
    assert index == {"eth_mdc": {"U1.5", "U1.6"}}
    assert isinstance(index, MappingProxyType)
    assert isinstance(index["eth_mdc"], frozenset)
    with pytest.raises(TypeError):
        index["other"] = frozenset({"U2.1"})  # type: ignore[index]
    with pytest.raises(AttributeError):
        index["eth_mdc"].add("U2.1")  # type: ignore[attr-defined]


def test_bidirectional_pin_net_index_preserves_native_values_and_folded_membership() -> None:
    observed = NetlistContract(
        components={},
        nets={
            "USB_DP": ("J1.1", "U2.3"),
            "usb_dp": ("j1.1", "U2.4"),
            "USB_DM": ("J1.2",),
        },
    )

    index = netlist_pin_adjacency_index(observed)
    assert get_type_hints(netlist_pin_adjacency_index)["return"] == NetlistPinAdjacencyIndex
    assert get_type_hints(NetlistPinAdjacencyIndex)["nets_by_pin_key"] == NetlistPinNetIndex
    assert (
        get_type_hints(NetlistPinAdjacencyIndex)["pin_keys_by_net_key"]
        == NetlistCasefoldedNetPinKeyIndex
    )
    assert index.nets_by_pin_key["j1.1"] == {"USB_DP", "usb_dp"}
    assert index.pin_keys_by_net_key["usb_dp"] == {"j1.1", "u2.3", "u2.4"}
    assert isinstance(index.nets_by_pin_key, MappingProxyType)
    assert isinstance(index.pin_keys_by_net_key, MappingProxyType)
    assert isinstance(index.nets_by_pin_key["j1.1"], frozenset)
    assert isinstance(index.pin_keys_by_net_key["usb_dp"], frozenset)
    with pytest.raises(FrozenInstanceError):
        index.nets_by_pin_key = NetlistPinNetIndex(MappingProxyType({}))  # type: ignore[misc]
    with pytest.raises(TypeError):
        index.pin_keys_by_net_key["usb_dm"] = frozenset({"j1.3"})  # type: ignore[index]


def test_pin_evidence_index_combines_known_keys_and_net_assignments_read_only() -> None:
    observed = NetlistContract(
        components={},
        nets={"DATA": ("u1.2", "R9.4")},
        component_pin_numbers={"U1": ("1", "2")},
        pin_functions={"J2.3": "input"},
        pin_electrical_types={"C3.7": "passive"},
    )

    index = netlist_pin_evidence_index(observed)
    assert get_type_hints(netlist_pin_evidence_index)["return"] == NetlistPinEvidenceIndex
    assert index.known_pin_keys == {"u1.1", "u1.2", "j2.3", "r9.4"}
    assert isinstance(index.known_pin_keys, frozenset)
    assert get_type_hints(NetlistPinEvidenceIndex)["known_pin_keys"] == NetlistPinKeySet
    assert "c3.7" not in index.known_pin_keys
    assert get_type_hints(NetlistPinEvidenceIndex)["observed_pin_evidence_keys"] == NetlistPinKeySet
    assert (
        get_type_hints(NetlistPinEvidenceIndex)["function_or_net_assignment_pin_keys"]
        == NetlistPinKeySet
    )
    assert index.electrical_type_pin_keys == {"c3.7"}
    assert isinstance(index.electrical_type_pin_keys, frozenset)
    assert index.electrical_types_by_pin_key == {"c3.7": "passive"}
    assert isinstance(index.electrical_types_by_pin_key, MappingProxyType)
    assert (
        get_type_hints(NetlistPinEvidenceIndex)["electrical_types_by_pin_key"]
        == NetlistPinElectricalTypeIndex
    )
    assert index.all_reported_pin_keys == {"u1.1", "u1.2", "j2.3", "r9.4", "c3.7"}
    assert isinstance(index.all_reported_pin_keys, frozenset)
    assert index.observed_pin_evidence_keys == {"u1.2", "j2.3", "r9.4", "c3.7"}
    assert isinstance(index.observed_pin_evidence_keys, frozenset)
    assert index.function_or_net_assignment_pin_keys == {"u1.2", "j2.3", "r9.4"}
    assert isinstance(index.function_or_net_assignment_pin_keys, frozenset)
    assert "u1.1" not in index.observed_pin_evidence_keys
    assert "c3.7" not in index.function_or_net_assignment_pin_keys
    assert index.net_assignments == {"u1.2": {"DATA"}, "r9.4": {"DATA"}}
    assert isinstance(index.net_assignments, MappingProxyType)
    assert isinstance(index.net_assignments["u1.2"], frozenset)
    with pytest.raises(FrozenInstanceError):
        index.known_pin_keys = NetlistPinKeySet(frozenset())  # type: ignore[misc]
    with pytest.raises(TypeError):
        index.net_assignments["u2.1"] = frozenset({"OTHER_NET"})  # type: ignore[index]
    with pytest.raises(TypeError):
        index.electrical_types_by_pin_key["u2.1"] = "input"  # type: ignore[index]


def test_observed_pin_numbers_route_functions_and_both_net_states_read_only() -> None:
    observed = NetlistContract(
        components={},
        nets={"DATA": ("U1.2", "R9.4")},
        unconnected_nets={"no_connect": ("u1.3", "J2.1")},
        pin_functions={"j2.2": "input", "U1.2": "data"},
    )

    pin_numbers = netlist_observed_pin_numbers_by_reference(observed)
    assert (
        get_type_hints(netlist_observed_pin_numbers_by_reference)["return"]
        == NetlistObservedPinNumbersByReference
    )
    assert pin_numbers == {"u1": {"2", "3"}, "r9": {"4"}, "j2": {"1", "2"}}
    assert isinstance(pin_numbers, MappingProxyType)
    assert isinstance(pin_numbers["u1"], frozenset)
    with pytest.raises(TypeError):
        pin_numbers["u2"] = frozenset({"1"})  # type: ignore[index]


def test_index_casefolds_pins_and_preserves_all_exact_net_assignments() -> None:
    observed = NetlistContract(
        components={},
        nets={"z_NET": ("U1.1",), "A_NET": ("u1.1", "J1.1")},
    )

    index = netlist_pin_net_index(observed)
    assert index == {
        "u1.1": {"A_NET", "z_NET"},
        "j1.1": {"A_NET"},
    }
    assert isinstance(index["u1.1"], frozenset)
    with pytest.raises(TypeError):
        index["u2.1"] = frozenset({"OTHER_NET"})  # type: ignore[index]
    with pytest.raises(AttributeError):
        index["u1.1"].add("OTHER_NET")  # type: ignore[attr-defined]


def test_sorted_pin_projection_keeps_exact_names_and_collapses_same_net_duplicates() -> None:
    observed = NetlistContract(
        components={},
        nets={
            "z_NET": ("U1.1", "u1.1"),
            "A_NET": ("u1.1", "U1.1"),
            "B_NET": ("J1.1",),
        },
    )

    index = netlist_pin_net_index(observed)
    assert get_type_hints(netlist_pin_nets_sorted)["pin_net_index"] == NetlistPinNetIndex
    assert netlist_pin_nets_sorted(index, "u1.1") == ("A_NET", "z_NET")
    assert netlist_pin_nets_sorted(index, "missing.1") == ()


def test_casefold_sorted_pin_projection_preserves_native_net_spelling() -> None:
    observed = NetlistContract(
        components={},
        nets={
            "Zulu": ("U1.1",),
            "alpha": ("u1.1",),
            "Beta": ("U1.1",),
        },
    )

    index = netlist_pin_net_index(observed)
    assert netlist_pin_nets_casefold_sorted(index, "u1.1") == ("alpha", "Beta", "Zulu")


def test_exact_index_preserves_native_pin_spelling_and_is_read_only() -> None:
    observed = NetlistContract(
        components={},
        nets={"z_NET": ("U1.1",), "A_NET": ("u1.1", "J1.1"), "B_NET": ("U1.1",)},
    )

    index = netlist_exact_pin_net_index(observed)
    assert index == {
        "U1.1": {"z_NET", "B_NET"},
        "u1.1": {"A_NET"},
        "J1.1": {"A_NET"},
    }
    assert isinstance(index["U1.1"], frozenset)
    with pytest.raises(TypeError):
        index["U2.1"] = frozenset({"OTHER_NET"})  # type: ignore[index]
    with pytest.raises(AttributeError):
        index["U1.1"].add("OTHER_NET")  # type: ignore[attr-defined]


def test_occurrence_index_preserves_duplicate_assignments_and_native_order() -> None:
    observed = NetlistContract(
        components={},
        nets={"z_NET": ("U1.1",), "A_NET": ("u1.1", "U1.1")},
    )

    assignments = netlist_pin_net_assignments(observed)
    assert get_type_hints(netlist_pin_net_assignments)["return"] == NetlistPinNetAssignmentsByPin
    assert isinstance(assignments, MappingProxyType)
    assert assignments == {"u1.1": ("z_NET", "A_NET", "A_NET")}
    with pytest.raises(TypeError):
        cast(MutableMapping[str, tuple[str, ...]], assignments)["u2.1"] = ("OTHER_NET",)


def test_inventory_lookup_distinguishes_missing_inventory_from_missing_pin() -> None:
    observed = NetlistContract(
        components={},
        nets={},
        component_pin_numbers={"U1": ("1", "2")},
    )

    assert netlist_pin_inventory_contains(observed, "u1.2") is True
    assert netlist_pin_inventory_contains(observed, "U1.3") is False
    assert netlist_pin_inventory_contains(observed, "U1") is False
    assert netlist_pin_inventory_contains(observed, "J1.1") is None

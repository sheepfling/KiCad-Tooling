"""Keep complete connector peer pin inventories named and read-only."""

from __future__ import annotations

from collections.abc import MutableMapping
from types import MappingProxyType
from typing import cast, get_type_hints

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_groups import (
    ConnectorObservedPinNumbersByReference,
    complete_connector_footprint_peer_pin_inventory,
    observed_connector_pin_numbers,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import peer_metadata_divergence_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.architecture,
]


def test_observed_connector_pin_numbers_have_a_typed_read_only_source_view() -> None:
    observed = NetlistContract(
        components={},
        nets={"DATA": ("J1.3", "j1.3")},
        unconnected_nets={"no_connect": ("J1.4",)},
        pin_functions={"J1.1": "input"},
        pin_electrical_types={"j1.2": "passive"},
        component_pin_numbers={"J1": ("1", "2", "3", "4", "5")},
    )

    observed_numbers = observed_connector_pin_numbers(observed)

    assert (
        get_type_hints(observed_connector_pin_numbers)["return"]
        is ConnectorObservedPinNumbersByReference
    )
    assert observed_numbers == {"j1": frozenset({"1", "2", "3", "4"})}
    assert isinstance(observed_numbers, MappingProxyType)
    assert isinstance(observed_numbers["j1"], frozenset)
    with pytest.raises(TypeError):
        observed_numbers["j2"] = frozenset({"1"})  # type: ignore[index]
    with pytest.raises(AttributeError):
        observed_numbers["j1"].add("5")  # type: ignore[attr-defined]


def test_complete_inventory_names_shared_and_native_pin_numbers() -> None:
    inventory = complete_connector_footprint_peer_pin_inventory(
        peer_metadata_divergence_netlist(),
        ("J1", "J2"),
    )

    assert inventory is not None
    assert inventory.pin_numbers == ("1", "2")
    assert inventory.displayed_numbers_by_reference == {
        "j1": {"1": "1", "2": "2"},
        "j2": {"1": "1", "2": "2"},
    }


def test_inventory_display_number_views_cannot_be_mutated() -> None:
    inventory = complete_connector_footprint_peer_pin_inventory(
        peer_metadata_divergence_netlist(),
        ("J1", "J2"),
    )

    assert inventory is not None
    displayed = cast(
        MutableMapping[str, MutableMapping[str, str]],
        inventory.displayed_numbers_by_reference,
    )
    with pytest.raises(TypeError):
        displayed["j1"]["1"] = "changed"
    with pytest.raises(TypeError):
        displayed["j3"] = {"1": "1"}

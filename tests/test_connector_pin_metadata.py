"""Source-bound native connector pin metadata index behavior."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo.connector_pin_metadata import (
    ConnectorPinMetadataIndexes,
    connector_pin_metadata_matches_inventory,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def observed_netlist(
    *,
    functions: Mapping[str, str],
    electrical_types: Mapping[str, str],
) -> NetlistContract:
    return NetlistContract(
        components={},
        nets={},
        pin_functions=functions,
        pin_electrical_types=electrical_types,
    )


def test_connector_pin_metadata_indexes_retain_and_freeze_their_netlist_source() -> None:
    observed = observed_netlist(
        functions={"J1.1": "CANH", "J1.2": "CANL"},
        electrical_types={"J1.1": "passive", "J1.2": "passive"},
    )

    indexes = ConnectorPinMetadataIndexes(observed)

    assert indexes.source_netlist is observed
    assert indexes.functions_by_pin_key == {"j1.1": "CANH", "j1.2": "CANL"}
    assert indexes.electrical_types_by_pin_key == {
        "j1.1": "passive",
        "j1.2": "passive",
    }
    assert isinstance(indexes.functions_by_pin_key, MappingProxyType)
    assert isinstance(indexes.electrical_types_by_pin_key, MappingProxyType)
    with pytest.raises(TypeError):
        indexes.functions_by_pin_key["j1.1"] = "TX"


def test_connector_pin_metadata_inventory_requires_complete_unambiguous_metadata() -> None:
    complete = ConnectorPinMetadataIndexes(
        observed_netlist(
            functions={"J1.1": "CANH", "J1.2": "CANL"},
            electrical_types={"J1.1": "passive", "J1.2": "passive"},
        )
    )
    ambiguous = ConnectorPinMetadataIndexes(
        observed_netlist(
            functions={"J1.1": "CANH", "j1.1": "CANH", "J1.2": "CANL"},
            electrical_types={"J1.1": "passive", "J1.2": "passive"},
        )
    )

    assert connector_pin_metadata_matches_inventory("J1", ("1", "2"), complete)
    assert not connector_pin_metadata_matches_inventory("J1", ("1", "3"), complete)
    assert not connector_pin_metadata_matches_inventory("J1", ("1", "2"), ambiguous)

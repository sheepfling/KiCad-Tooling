"""Keep validated native netlist observations immutable and serializable."""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import cast

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import (
    ComponentContract,
    NetlistContract,
)

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

NETLIST_MAPPING_FIELDS = (
    "components",
    "nets",
    "unconnected_nets",
    "component_symbols",
    "pin_functions",
    "pin_electrical_types",
    "component_pin_numbers",
)


def test_netlist_observation_maps_are_copied_frozen_and_serializable() -> None:
    component = ComponentContract(value="controller", footprint="Package_QFP:QFP-32")
    components = {"U1": component}
    nets = {"I2C_SDA": ("U1.1",)}
    unconnected_nets = {"unconnected-(U1-Pad2)": ("U1.2",)}
    component_symbols = {"U1": "MCU_ST_STM32G0B1xB"}
    pin_functions = {"U1.1": "I2C_SDA"}
    pin_electrical_types = {"U1.1": "bidirectional"}
    component_pin_numbers = {"U1": ("1", "2")}

    observed = NetlistContract(
        components=components,
        nets=nets,
        unconnected_nets=unconnected_nets,
        component_symbols=component_symbols,
        pin_functions=pin_functions,
        pin_electrical_types=pin_electrical_types,
        component_pin_numbers=component_pin_numbers,
    )

    components["U2"] = ComponentContract(value="changed", footprint="Package_QFP:QFP-48")
    nets["I2C_SCL"] = ("U1.3",)
    unconnected_nets["unconnected-(U1-Pad3)"] = ("U1.3",)
    component_symbols["U2"] = "changed"
    pin_functions["U1.3"] = "I2C_SCL"
    pin_electrical_types["U1.3"] = "input"
    component_pin_numbers["U2"] = ("1", "2")

    assert tuple(observed.components) == ("U1",)
    assert tuple(observed.nets) == ("I2C_SDA",)
    assert tuple(observed.unconnected_nets) == ("unconnected-(U1-Pad2)",)
    assert tuple(observed.component_symbols) == ("U1",)
    assert tuple(observed.pin_functions) == ("U1.1",)
    assert tuple(observed.pin_electrical_types) == ("U1.1",)
    assert tuple(observed.component_pin_numbers) == ("U1",)

    for field_name in NETLIST_MAPPING_FIELDS:
        writable_view = cast(
            MutableMapping[object, object],
            getattr(observed, field_name),
        )
        with pytest.raises(TypeError):
            writable_view["after-admission"] = "changed"

    python_dump = observed.model_dump(mode="python")
    json_dump = observed.model_dump(mode="json")
    assert all(isinstance(python_dump[name], dict) for name in NETLIST_MAPPING_FIELDS)
    assert all(isinstance(json_dump[name], dict) for name in NETLIST_MAPPING_FIELDS)
    assert NetlistContract.model_validate_json(observed.model_dump_json()) == observed

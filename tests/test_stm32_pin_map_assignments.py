"""Native assignment-index behavior for reviewed STM32 package pins."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.netlist_pin_assignments import netlist_pin_net_index
from kicad_tooling.hwrepo.stm32_pin_map import parse_cubemx_ioc, stm32_pin_map_mismatches
from kicad_tooling.hwrepo.stm32_pin_map_models import (
    Stm32CubeMxPinMap,
    Stm32PinRequirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.interface_lint]


def test_shared_pin_index_preserves_exact_duplicates_and_multi_net_ambiguity() -> None:
    content = b"PA0.Signal=GPIO_Input\nPA0.GPIO_Label=BUTTON\n"
    pin_map = Stm32CubeMxPinMap(
        id="main-mcu",
        basis="Synthetic reviewed package pin",
        reference="U1",
        expected_symbol="Synthetic:STM32",
        expected_part="STM32-SYNTHETIC",
        ioc_path="tests/fixtures/design_lint/stm32-pin-map/assigned.ioc",
        package_pins=("PA0",),
        pins=(
            Stm32PinRequirement(
                port_pin="PA0",
                symbol_pin="1",
                expected_net="USER_BUTTON",
                accepted_ioc_signals=("GPIO_Input",),
                accepted_ioc_gpio_labels=("BUTTON",),
            ),
        ),
    )
    observed = NetlistContract(
        components={"U1": ComponentContract(value="STM32-SYNTHETIC", footprint="Synthetic:LQFP")},
        component_symbols={"U1": "Synthetic:STM32"},
        component_pin_numbers={"U1": ("1",)},
        nets={
            "z_NET": ("u1.1", "U1.1"),
            "A_NET": ("U1.1",),
        },
    )
    document = parse_cubemx_ioc(content)
    ioc_sha256 = hashlib.sha256(content).hexdigest()

    direct = stm32_pin_map_mismatches(
        pin_map,
        observed,
        document,
        ioc_sha256=ioc_sha256,
        map_sha256="b" * 64,
        netlist_sha256="a" * 64,
    )
    indexed = stm32_pin_map_mismatches(
        pin_map,
        observed,
        document,
        ioc_sha256=ioc_sha256,
        map_sha256="b" * 64,
        netlist_sha256="a" * 64,
        pin_nets=netlist_pin_net_index(observed),
    )

    assert direct == indexed
    assert direct[0].observed_nets == ("A_NET", "z_NET")
    assert "U1.1 is on A_NET, z_NET; expected USER_BUTTON" in direct[0].issues

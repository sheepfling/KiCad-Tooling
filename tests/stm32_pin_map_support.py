"""Shared synthetic inputs for STM32/CubeMX pin-map regressions."""

from __future__ import annotations

from pathlib import Path

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.stm32_pin_map_models import (
    Stm32CubeMxPinMap,
    Stm32PinExclusion,
    Stm32PinRequirement,
)

_ROOT = Path(__file__).resolve().parents[1]
IOC_FIXTURE = _ROOT / "tests/fixtures/design_lint/stm32-pin-map/valid.ioc"
IOC_CONFLICT_FORWARD = (
    _ROOT / "tests/fixtures/design_lint/stm32-pin-map/suffix-conflict-forward.ioc"
)
IOC_CONFLICT_REVERSED = (
    _ROOT / "tests/fixtures/design_lint/stm32-pin-map/suffix-conflict-reversed.ioc"
)
IOC_ESCAPED_PIN_KEY = _ROOT / "tests/fixtures/design_lint/stm32-pin-map/escaped-pin-key.ioc"
IOC_RELATIVE = "tests/fixtures/design_lint/stm32-pin-map/valid.ioc"
NETLIST_SHA256 = "a" * 64


def sample_map(ioc_path: str = IOC_RELATIVE) -> Stm32CubeMxPinMap:
    return Stm32CubeMxPinMap(
        id="main-mcu",
        basis="Synthetic reviewed STM32F103 package pin table",
        reference="U1",
        expected_symbol="Synthetic:STM32F103",
        expected_part="STM32F103C8T6",
        ioc_path=ioc_path,
        package_pins=("PA0", "PB6", "PB7", "PA13"),
        pins=(
            Stm32PinRequirement(
                port_pin="PA0",
                symbol_pin="1",
                expected_net="USER_BUTTON",
                accepted_ioc_signals=("GPIO_Input",),
                accepted_ioc_gpio_labels=("BUTTON",),
            ),
            Stm32PinRequirement(
                port_pin="PB6",
                symbol_pin="2",
                expected_net="I2C_SCL",
                accepted_ioc_signals=("I2C1_SCL",),
                accepted_ioc_gpio_labels=("SCL",),
            ),
            Stm32PinRequirement(
                port_pin="PB7",
                symbol_pin="3",
                expected_net="I2C_SDA",
                accepted_ioc_signals=("I2C1_SDA",),
                accepted_ioc_gpio_labels=("SDA",),
            ),
        ),
        exclusions=(
            Stm32PinExclusion(
                port_pin="PA13", reason="Reserved for the reviewed SWD debug interface"
            ),
        ),
    )


def sample_netlist(*, wrong_symbol: bool = False, dnp: bool = False) -> NetlistContract:
    return NetlistContract(
        components={"U1": ComponentContract(value="STM32F103C8T6", footprint="Synthetic:LQFP-48")},
        nets={"USER_BUTTON": ("U1.1",), "I2C_SCL": ("U1.2",), "I2C_SDA": ("U1.3",)},
        dnp_components=("U1",) if dnp else (),
        component_symbols={"U1": "Synthetic:WrongPart" if wrong_symbol else "Synthetic:STM32F103"},
        component_pin_numbers={"U1": ("1", "2", "3", "34")},
    )


def coach(observed: NetlistContract) -> ContractCoachReport:
    return ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-stm32-map",
        observed=observed,
        netlist_sha256=NETLIST_SHA256,
    )

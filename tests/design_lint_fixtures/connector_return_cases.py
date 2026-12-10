"""Synthetic native-netlist cases for the connector-return fixture lane."""

from __future__ import annotations

from kicad_tooling.hwrepo.models import ComponentContract, NetlistContract


def return_case_contracts() -> dict[str, NetlistContract]:
    """Return synthetic fault and control netlists for this theme."""
    return {
        "fault": NetlistContract(
            components={},
            nets={
                "GND1": ("J1.1", "J1.2"),
                "GND2": ("J2.1", "J2.2"),
            },
            component_symbols={"J1": "Synthetic:Port6", "J2": "Synthetic:Port6"},
            component_pin_numbers={
                f"J{reference}": tuple(str(pin) for pin in range(1, 7)) for reference in (1, 2)
            },
            pin_functions={f"J{reference}.{pin}": "GND" for reference in (1, 2) for pin in (1, 2)},
        ),
        "control": NetlistContract(
            components={},
            nets={"GND": ("J1.1", "J1.2", "J2.1", "J2.2")},
            component_symbols={"J1": "Synthetic:Port6", "J2": "Synthetic:Port6"},
            component_pin_numbers={
                f"J{reference}": tuple(str(pin) for pin in range(1, 7)) for reference in (1, 2)
            },
            pin_functions={f"J{reference}.{pin}": "GND" for reference in (1, 2) for pin in (1, 2)},
        ),
        "cross-symbol-fault": NetlistContract(
            components={},
            nets={
                "USB_RETURN": ("J1.4",),
                "USB_SUPPLY": ("J1.1",),
                "SERIAL_RETURN": ("J2.7",),
                "SERIAL_SUPPLY": ("J2.9",),
                "CHASSIS": ("J3.1",),
            },
            component_symbols={
                "J1": "Synthetic:UsbPort",
                "J2": "Synthetic:SerialPort",
                "J3": "Synthetic:ShieldPort",
            },
            pin_functions={
                "J1.4": "GND",
                "J1.1": "PWR",
                "J2.7": "RTN",
                "J2.9": "PWR",
                "J3.1": "SHIELD",
            },
        ),
        "cross-symbol-control": NetlistContract(
            components={},
            nets={
                "COMMON_RETURN": ("J1.4", "J2.7"),
                "COMMON_SUPPLY": ("J1.1", "J2.9"),
                "CHASSIS": ("J3.1",),
            },
            component_symbols={
                "J1": "Synthetic:UsbPort",
                "J2": "Synthetic:SerialPort",
                "J3": "Synthetic:ShieldPort",
            },
            pin_functions={
                "J1.4": "GND",
                "J1.1": "PWR",
                "J2.7": "RTN",
                "J2.9": "PWR",
                "J3.1": "SHIELD",
            },
        ),
        "cross-symbol-compound-fault": NetlistContract(
            components={},
            nets={
                "USB_RETURN": ("J1.4",),
                "USB_SUPPLY": ("J1.1",),
                "SERIAL_RETURN": ("J2.7",),
                "SERIAL_SUPPLY": ("J2.9",),
                "CHASSIS": ("J3.1",),
            },
            component_symbols={
                "J1": "Synthetic:UsbPort",
                "J2": "Synthetic:SerialPort",
                "J3": "Synthetic:ShieldPort",
            },
            pin_functions={
                "J1.4": "USB_GND",
                "J1.1": "USB_VBUS",
                "J2.7": "SERIAL_RETURN",
                "J2.9": "SERIAL_VBUS",
                "J3.1": "USB_SHIELD_GND",
            },
        ),
        "cross-symbol-compound-control": NetlistContract(
            components={},
            nets={
                "COMMON_RETURN": ("J1.4", "J2.7"),
                "COMMON_SUPPLY": ("J1.1", "J2.9"),
                "CHASSIS": ("J3.1",),
            },
            component_symbols={
                "J1": "Synthetic:UsbPort",
                "J2": "Synthetic:SerialPort",
                "J3": "Synthetic:ShieldPort",
            },
            pin_functions={
                "J1.4": "USB_GND",
                "J1.1": "USB_VBUS",
                "J2.7": "SERIAL_RETURN",
                "J2.9": "SERIAL_VBUS",
                "J3.1": "USB_SHIELD_GND",
            },
        ),
        "cross-symbol-open": NetlistContract(
            components={},
            nets={
                "COMMON_RETURN": ("J1.4",),
                "COMMON_SUPPLY": ("J1.1", "J2.9"),
                "CHASSIS": ("J3.1",),
            },
            component_symbols={
                "J1": "Synthetic:UsbPort",
                "J2": "Synthetic:SerialPort",
                "J3": "Synthetic:ShieldPort",
            },
            pin_functions={
                "J1.4": "GND",
                "J1.1": "PWR",
                "J2.7": "RTN",
                "J2.9": "PWR",
                "J3.1": "SHIELD",
            },
        ),
        "peer-scope-split-return-fault": NetlistContract(
            components={},
            nets={
                "+5V": ("J1.1",),
                "+3V3": ("J2.1",),
                "+12V": ("J3.1",),
                "RETURN_A": ("J1.2",),
                "RETURN_B": ("J2.2",),
                "RETURN_C": ("J3.2",),
            },
            component_symbols={f"J{reference}": "Lint:PeerPowerPort" for reference in range(1, 4)},
            component_pin_numbers={f"J{reference}": ("1", "2") for reference in range(1, 4)},
            pin_functions={
                **{f"J{reference}.1": "Pin_1" for reference in range(1, 4)},
                **{f"J{reference}.2": "GND" for reference in range(1, 4)},
            },
        ),
        "four-db9-fault": NetlistContract(
            components={
                f"J{reference}": ComponentContract(value="Synthetic DB9", footprint="Synthetic:DB9")
                for reference in range(1, 5)
            },
            nets={
                **{
                    f"RETURN_PORT_{reference}": (f"J{reference}.7", f"J{reference}.9")
                    for reference in range(1, 5)
                },
                **{
                    f"SIGNAL{pin}": tuple(f"J{reference}.{pin}" for reference in range(1, 5))
                    for pin in (1, 2, 3, 4, 5, 6, 8)
                },
            },
            component_symbols={f"J{reference}": "Lint:DB9" for reference in range(1, 5)},
            component_pin_numbers={
                f"J{reference}": tuple(str(pin) for pin in range(1, 10))
                for reference in range(1, 5)
            },
            pin_functions={
                f"J{reference}.{pin}": "GND" if pin in {7, 9} else f"SIGNAL{pin}"
                for reference in range(1, 5)
                for pin in range(1, 10)
            },
        ),
        "four-db9-neutral-fault": NetlistContract(
            components={},
            nets={
                **{
                    f"NET_{chr(64 + reference)}": (
                        f"J{reference}.7",
                        f"J{reference}.9",
                    )
                    for reference in range(1, 5)
                },
                **{
                    f"SIGNAL{pin}": tuple(f"J{reference}.{pin}" for reference in range(1, 5))
                    for pin in (1, 2, 3, 4, 5, 6, 8)
                },
            },
            component_symbols={f"J{reference}": "Lint:DB9" for reference in range(1, 5)},
            component_pin_numbers={
                f"J{reference}": tuple(str(pin) for pin in range(1, 10))
                for reference in range(1, 5)
            },
            pin_functions={
                f"J{reference}.{pin}": str(pin) if pin in {7, 9} else f"SIGNAL{pin}"
                for reference in range(1, 5)
                for pin in range(1, 10)
            },
        ),
        "four-db9-neutral-control": NetlistContract(
            components={},
            nets={
                "NET_COMMON": tuple(
                    f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                ),
                **{
                    f"SIGNAL{pin}": tuple(f"J{reference}.{pin}" for reference in range(1, 5))
                    for pin in (1, 2, 3, 4, 5, 6, 8)
                },
            },
            component_symbols={f"J{reference}": "Lint:DB9" for reference in range(1, 5)},
            component_pin_numbers={
                f"J{reference}": tuple(str(pin) for pin in range(1, 10))
                for reference in range(1, 5)
            },
            pin_functions={
                f"J{reference}.{pin}": str(pin) if pin in {7, 9} else f"SIGNAL{pin}"
                for reference in range(1, 5)
                for pin in range(1, 10)
            },
        ),
        "four-db9-control": NetlistContract(
            components={
                f"J{reference}": ComponentContract(value="Synthetic DB9", footprint="Synthetic:DB9")
                for reference in range(1, 5)
            },
            nets={
                "COMMON_RETURN": tuple(
                    f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                ),
                **{
                    f"SIGNAL{pin}": tuple(f"J{reference}.{pin}" for reference in range(1, 5))
                    for pin in (1, 2, 3, 4, 5, 6, 8)
                },
            },
            component_symbols={f"J{reference}": "Lint:DB9" for reference in range(1, 5)},
            component_pin_numbers={
                f"J{reference}": tuple(str(pin) for pin in range(1, 10))
                for reference in range(1, 5)
            },
            pin_functions={
                f"J{reference}.{pin}": "GND" if pin in {7, 9} else f"SIGNAL{pin}"
                for reference in range(1, 5)
                for pin in range(1, 10)
            },
        ),
    }


def pwm_return_case_contracts() -> dict[str, NetlistContract]:
    """Return the synthetic split/common 0V PWM return fault and control."""
    base = return_case_contracts()["four-db9-fault"]
    signal_nets = {
        name: pins for name, pins in base.nets.items() if not name.startswith("RETURN_PORT_")
    }
    return {
        "four-db9-pwm-fault": base.model_copy(
            update={
                "nets": {
                    **signal_nets,
                    **{
                        f"0V PWM {reference}": (f"J{reference}.7", f"J{reference}.9")
                        for reference in range(1, 5)
                    },
                }
            }
        ),
        "four-db9-pwm-control": base.model_copy(
            update={
                "nets": {
                    **signal_nets,
                    "0V PWM": tuple(
                        f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                    ),
                }
            }
        ),
    }


def ret_return_label_case_contracts() -> dict[str, NetlistContract]:
    """Return synthetic numbered, unindexed, and common return-label netlists."""
    neutral = return_case_contracts()["four-db9-neutral-fault"]
    common = return_case_contracts()["four-db9-neutral-control"]
    identified = return_case_contracts()["four-db9-fault"]
    signal_nets = {name: pins for name, pins in neutral.nets.items() if name.startswith("SIGNAL")}
    identified_signal_nets = {
        name: pins for name, pins in identified.nets.items() if not name.startswith("RETURN_PORT_")
    }
    numbered_signal_pin_exclusions = {
        "J1.1",
        "J2.1",
        "J3.1",
        "J4.1",
        "J1.2",
        "J2.2",
    }
    numbered_signal_nets = {
        name: tuple(pin for pin in pins if pin not in numbered_signal_pin_exclusions)
        for name, pins in signal_nets.items()
        if any(pin not in numbered_signal_pin_exclusions for pin in pins)
    }
    return {
        "cpu-numbered-fault": identified.model_copy(
            update={
                "nets": {
                    **identified_signal_nets,
                    **{
                        f"CPU{reference}_GND": (f"J{reference}.7", f"J{reference}.9")
                        for reference in range(1, 5)
                    },
                }
            }
        ),
        "cpu-numbered-control": identified.model_copy(
            update={
                "nets": {
                    **identified_signal_nets,
                    "CPU_GND": tuple(
                        f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                    ),
                }
            }
        ),
        "ret-numbered-fault": neutral.model_copy(
            update={
                "nets": {
                    **numbered_signal_nets,
                    "CAN1_GND": ("J1.1",),
                    "CAN2_GND": ("J2.1",),
                    "I2C1_0V": ("J3.1",),
                    "I2C2_0V": ("J4.1",),
                    "SPI1_RET": ("J1.2",),
                    "SPI2_RET": ("J2.2",),
                    "GND": ("J3.2", "J4.2"),
                    **{
                        name: (f"J{reference}.7", f"J{reference}.9")
                        for reference, name in enumerate(
                            ("VSSA1", "VSSA2", "PORT3_RET", "PORT4_RET"), start=1
                        )
                    },
                },
                "pin_functions": {
                    **neutral.pin_functions,
                    **{f"J{reference}.{pin}": "GND" for reference in range(1, 5) for pin in (1, 2)},
                },
            }
        ),
        "rs-protocol-numbers-fault": neutral.model_copy(
            update={
                "nets": {
                    **signal_nets,
                    "RS232_GND": ("J1.7", "J1.9"),
                    "RS485_GND": ("J2.7", "J2.9"),
                    "RET": ("J3.7", "J3.9", "J4.7", "J4.9"),
                }
            }
        ),
        "ret-unindexed-fault": neutral.model_copy(
            update={
                "nets": {
                    **signal_nets,
                    "RET_USB": ("J1.7", "J1.9"),
                    "RET_SERIAL": ("J2.7", "J2.9"),
                    "UNRELATED_C": ("J3.7", "J3.9"),
                    "UNRELATED_D": ("J4.7", "J4.9"),
                }
            }
        ),
        "avss-dvss-fault": neutral.model_copy(
            update={
                "nets": {
                    **signal_nets,
                    "AVSS": ("J1.7", "J1.9"),
                    "DVSS": ("J2.7", "J2.9"),
                    "UNRELATED_C": ("J3.7", "J3.9"),
                    "UNRELATED_D": ("J4.7", "J4.9"),
                }
            }
        ),
        "avss-dvss-control": neutral.model_copy(
            update={
                "nets": {
                    **signal_nets,
                    "AVSENSE": ("J1.7", "J1.9"),
                    "DVSENSE": ("J2.7", "J2.9"),
                    "UNRELATED_C": ("J3.7", "J3.9"),
                    "UNRELATED_D": ("J4.7", "J4.9"),
                }
            }
        ),
        "ret-control": common.model_copy(
            update={
                "nets": {
                    **{
                        name: pins
                        for name, pins in common.nets.items()
                        if name.startswith("SIGNAL")
                    },
                    "RET": tuple(
                        f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                    ),
                }
            }
        ),
        "vmot-rail": common.model_copy(
            update={
                "nets": {
                    **{
                        name: pins
                        for name, pins in common.nets.items()
                        if name.startswith("SIGNAL")
                    },
                    "VMOT": tuple(
                        f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                    ),
                }
            }
        ),
        "vminus-rail": common.model_copy(
            update={
                "nets": {
                    **{
                        name: pins
                        for name, pins in common.nets.items()
                        if name.startswith("SIGNAL")
                    },
                    "V-": tuple(
                        f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                    ),
                }
            }
        ),
        "vss-control": common.model_copy(
            update={
                "nets": {
                    **{
                        name: pins
                        for name, pins in common.nets.items()
                        if name.startswith("SIGNAL")
                    },
                    "VSSA": tuple(
                        f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9)
                    ),
                },
                "pin_functions": {
                    **common.pin_functions,
                    **{f"J{reference}.{pin}": "GND" for reference in range(1, 5) for pin in (7, 9)},
                },
            }
        ),
    }


def return_positive_rail_case_contracts() -> dict[str, NetlistContract]:
    """Return native-lane cases for a return pin on +5V and a common-return control."""
    control = return_case_contracts()["control"]
    fault_nets = dict(control.nets)
    fault_nets["GND"] = tuple(pin for pin in control.nets["GND"] if not pin.startswith("J1."))
    fault_nets["+5V"] = ("J1.1", "J1.2")
    fault = control.model_copy(update={"nets": fault_nets})
    return {
        "return-positive-rail-fault": fault,
        "return-positive-rail-control": control,
    }

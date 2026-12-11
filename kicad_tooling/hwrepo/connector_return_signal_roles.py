"""Exact native-function role recognition used by connector return checks."""

from __future__ import annotations

from collections.abc import Set as AbstractSet

from .bus_signal_pairs import (
    ethernet_data_pair_function_role,
    ethernet_management_function_role,
    usb_c_superspeed_lane_function_role,
    usb_data_function_identity,
    usb_superspeed_function_identity,
)
from .bus_signal_roles import can_function_role, i2c_signal_role, i3c_signal_identity, usb_c_cc_role
from .can_signal_functions import can_signal_role_and_channel
from .netlist_contract_models import NetlistContract
from .rs485_data_functions import explicit_rs485_transceiver_identity, rs485_data_pin_role
from .serial_participants import serial_function_role_and_channel
from .spi_participants import spi_signal_role_and_channel


def connector_return_protocol_signal_role(
    function: str,
    reference: str,
    connector_references: AbstractSet[str],
    observed: NetlistContract,
) -> str | None:
    """Classify supported native protocol pin functions without net-name inference."""
    if (role := i2c_signal_role(function)) is not None:
        return f"I2C {role}"
    if (identity := i3c_signal_identity(function)) is not None:
        return f"I3C {identity.role}"
    if (role := can_function_role(function)) is not None:
        return f"CAN {role}"
    if (role_channel := can_signal_role_and_channel(function)) is not None:
        return f"CAN {role_channel[0].upper()} {role_channel[1]}"
    if (role_channel := serial_function_role_and_channel(function)) is not None:
        return f"UART {role_channel[0].upper()} {role_channel[1]}"
    if (role_channel := spi_signal_role_and_channel(function)) is not None:
        return f"SPI {role_channel[0]} {role_channel[1]}"
    if (role := ethernet_data_pair_function_role(function)) is not None:
        return f"Ethernet {role[0]} {role[1]}"
    if (role := ethernet_management_function_role(function)) is not None:
        return f"Ethernet management {role}"
    if (identity := usb_data_function_identity(function)) is not None:
        return f"USB data {identity[0] or 'unindexed'} {identity[1]}"
    if (identity := usb_superspeed_function_identity(function)) is not None:
        return f"{identity[0]} {identity[1]}"
    if (role := usb_c_superspeed_lane_function_role(function)) is not None:
        return f"{role[0]} {role[1]}"
    if (role := usb_c_cc_role(function)) is not None:
        return f"USB-C {role}"
    if reference.casefold() not in connector_references:
        transceiver = explicit_rs485_transceiver_identity(observed, reference)
        if transceiver is not None and (role := rs485_data_pin_role(function)) is not None:
            return f"RS-485 {role.upper()}"
    return None

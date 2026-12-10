"""Translate unconnected protocol-pin observations."""

from __future__ import annotations

from .bus_signal_roles import unconnected_interface_pins
from .can_unconnected_direction_pins import unconnected_can_direction_pins
from .design_lint_types import Candidate
from .design_lint_unconnected_interface_candidate_evidence import (
    UnconnectedInterfaceCandidate,
    unconnected_interface_pin_description,
)
from .design_lint_usb_netlist_candidates import (
    UsbNetlistCandidateInputs,
    usb_unconnected_data_candidates,
)
from .i2c_unconnected_pins import unconnected_i2c_signal_pins
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .rs485_unconnected_line_pin import rs485_unconnected_line_pin_candidates
from .serial_unconnected_pins import unconnected_serial_function_pins
from .spi_unconnected_clock_pin import unconnected_spi_clock_function_pins
from .spi_unconnected_data_pins import unconnected_spi_data_function_pins
from .usb_c_sbu_unconnected_pin import usb_c_sbu_unconnected_pin_candidates


def unconnected_interface_candidates(
    observed: NetlistContract,
    *,
    netlist_sha256: Digest | None = None,
    include_usb_data: bool = True,
) -> tuple[Candidate, ...]:
    """Build review prompts for unconnected protocol pins, optionally excluding USB data."""
    found: list[Candidate] = []
    for pin in unconnected_i2c_signal_pins(observed):
        found.append(
            UnconnectedInterfaceCandidate.from_source_evidence(
                source_evidence=pin,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    f"This I2C {pin.role} function pin is unassigned while its paired SDA/SCL "
                    f"pin {pin.paired_pin} is assigned to {pin.paired_net}. Review whether "
                    "the interface is intentionally partial or a connection is missing. The "
                    "function names do not establish bus intent or PCB routing."
                ),
            )
        )
    for pin in unconnected_can_direction_pins(observed):
        role = pin.role.upper()
        paired_role = "RX" if role == "TX" else "TX"
        found.append(
            UnconnectedInterfaceCandidate.from_source_evidence(
                source_evidence=pin,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    f"This CAN/FDCAN {role} function pin has no net assignment while its "
                    f"paired {paired_role} pin {pin.paired_pin} is assigned to "
                    f"{pin.paired_net}. Review whether this channel is intentionally "
                    "one-way or a connection is missing. Pin functions do not establish "
                    "channel use or PCB routing."
                ),
            )
        )
    for pin in unconnected_interface_pins(observed):
        description = unconnected_interface_pin_description(pin)
        found.append(
            UnconnectedInterfaceCandidate.from_source_evidence(
                source_evidence=pin,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    f"This named {description} pin has no net assignment. Review whether it is "
                    "intentionally unused or a connection is missing."
                ),
            )
        )
    if include_usb_data:
        found.extend(
            usb_unconnected_data_candidates(
                UsbNetlistCandidateInputs(observed=observed, netlist_sha256=netlist_sha256)
            )
        )
    for pin in unconnected_spi_data_function_pins(observed):
        found.append(
            UnconnectedInterfaceCandidate.from_source_evidence(
                source_evidence=pin,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    "This native SPI data-function pin has no net assignment while another "
                    "data pin on the same fitted IC and channel is assigned. Review whether "
                    "the function is intentionally unused or a connection is missing. This "
                    "evidence does not establish SPI use or PCB routing."
                ),
            )
        )
    for pin in unconnected_spi_clock_function_pins(observed):
        found.append(
            UnconnectedInterfaceCandidate.from_source_evidence(
                source_evidence=pin,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    "This native SPI clock-function pin has no net assignment while another "
                    "recognized pin on the same fitted IC and channel is assigned. Review "
                    "whether the clock is intentionally unused or a connection is missing. "
                    "This evidence does not establish SPI use or PCB routing."
                ),
            )
        )
    for pin in unconnected_serial_function_pins(observed):
        role = pin.role.upper()
        found.append(
            UnconnectedInterfaceCandidate.from_source_evidence(
                source_evidence=pin,
                subject=f"{pin.pin}: {pin.function}",
                message=(
                    f"This UART/USART {role} function pin has no net assignment while another "
                    "pin in the same component/channel is assigned. Review whether the channel "
                    "is intentionally one-way or a connection is missing. This evidence does "
                    "not establish UART use or PCB routing."
                ),
            )
        )
    found.extend(rs485_unconnected_line_pin_candidates(observed))
    found.extend(usb_c_sbu_unconnected_pin_candidates(observed, netlist_sha256=netlist_sha256))
    return tuple(found)

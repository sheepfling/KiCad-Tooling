"""Source-bound native pin inventories for RS-485 partial-pair review."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_references import is_integrated_circuit_reference
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import NetlistPinNetIndex, netlist_pin_net_index
from .rs485_data_functions import explicit_rs485_transceiver_identity


@dataclass(frozen=True, slots=True)
class Rs485PinFunction:
    """One native pin number and its authored function text."""

    pin: str
    number: str
    function: str


def _pin_functions_for_reference(
    observed: NetlistContract,
    reference: str,
) -> tuple[Rs485PinFunction, ...]:
    functions: list[Rs485PinFunction] = []
    for pin, function in observed.pin_functions.items():
        pin_reference, separator, number = pin.rpartition(".")
        if separator and pin_reference.casefold() == reference.casefold() and number:
            functions.append(Rs485PinFunction(pin=pin, number=number, function=function))
    return tuple(sorted(functions, key=lambda item: (item.pin.casefold(), item.pin)))


@dataclass(frozen=True, slots=True)
class Rs485TransceiverPinInventory:
    """Complete, fitted RS-485 IC pin functions bound to one observed netlist."""

    observed: NetlistContract
    reference: str
    identity_basis: str
    pin_numbers: tuple[str, ...]
    pin_functions: tuple[Rs485PinFunction, ...]
    net_assignments: NetlistPinNetIndex

    def __post_init__(self) -> None:
        references = tuple(
            reference
            for reference in self.observed.components
            if reference.casefold() == self.reference.casefold()
        )
        if references != (self.reference,) or not is_integrated_circuit_reference(self.reference):
            raise ValueError("RS-485 pin inventory requires one current IC reference")
        if self.reference.casefold() in {
            reference.casefold() for reference in self.observed.dnp_components
        }:
            raise ValueError("RS-485 pin inventory requires a fitted component")

        identity = explicit_rs485_transceiver_identity(self.observed, self.reference)
        if identity is None or identity != self.identity_basis:
            raise ValueError("RS-485 identity basis must match the current native component")

        native_numbers = lookup_unique_casefold(self.observed.component_pin_numbers, self.reference)
        if native_numbers is None:
            raise ValueError("RS-485 pin inventory requires one native component pin list")
        expected_numbers = tuple(sorted(number.casefold() for number in native_numbers))
        if (
            not expected_numbers
            or len(set(expected_numbers)) != len(expected_numbers)
            or self.pin_numbers != expected_numbers
        ):
            raise ValueError("RS-485 pin numbers must match one complete unique native inventory")

        expected_functions = _pin_functions_for_reference(self.observed, self.reference)
        function_numbers = tuple(item.number.casefold() for item in expected_functions)
        if (
            self.pin_functions != expected_functions
            or len(set(function_numbers)) != len(function_numbers)
            or set(function_numbers) != set(expected_numbers)
        ):
            raise ValueError("RS-485 pin functions must cover the complete native inventory once")

        expected_assignments = netlist_pin_net_index(self.observed)
        if dict(self.net_assignments) != dict(expected_assignments):
            raise ValueError("RS-485 pin assignments must match the current native netlist")
        object.__setattr__(self, "net_assignments", expected_assignments)

    def one_sided_open_pair(
        self,
        first: Rs485PinFunction,
        second: Rs485PinFunction,
    ) -> Rs485OneSidedOpenPinPair | None:
        """Return the source pair only when exactly one pin has one assigned net."""
        if first not in self.pin_functions or second not in self.pin_functions:
            return None
        if first.pin.casefold() == second.pin.casefold():
            return None
        first_nets = self.net_assignments.get(first.pin.casefold(), frozenset())
        second_nets = self.net_assignments.get(second.pin.casefold(), frozenset())
        if len(first_nets) == 1 and not second_nets:
            return Rs485OneSidedOpenPinPair(
                inventory=self,
                open_pin=second,
                paired_pin=first,
                paired_net=next(iter(first_nets)),
            )
        if len(second_nets) == 1 and not first_nets:
            return Rs485OneSidedOpenPinPair(
                inventory=self,
                open_pin=first,
                paired_pin=second,
                paired_net=next(iter(second_nets)),
            )
        return None


@dataclass(frozen=True, slots=True)
class Rs485OneSidedOpenPinPair:
    """An open native pin and its uniquely assigned counterpart."""

    inventory: Rs485TransceiverPinInventory
    open_pin: Rs485PinFunction
    paired_pin: Rs485PinFunction
    paired_net: str

    def __post_init__(self) -> None:
        if (
            self.open_pin not in self.inventory.pin_functions
            or self.paired_pin not in self.inventory.pin_functions
            or self.open_pin.pin.casefold() == self.paired_pin.pin.casefold()
        ):
            raise ValueError("RS-485 open-pin evidence must reference two distinct native pins")
        open_nets = self.inventory.net_assignments.get(self.open_pin.pin.casefold(), frozenset())
        paired_nets = self.inventory.net_assignments.get(
            self.paired_pin.pin.casefold(), frozenset()
        )
        if open_nets or paired_nets != frozenset((self.paired_net,)):
            raise ValueError("RS-485 one-sided pair must match current open and assigned pins")


def rs485_transceiver_pin_inventories(
    observed: NetlistContract,
) -> tuple[Rs485TransceiverPinInventory, ...]:
    """Return source-bound complete pin inventories for explicit fitted RS-485 ICs."""
    component_references: dict[str, list[str]] = {}
    for reference in observed.components:
        component_references.setdefault(reference.casefold(), []).append(reference)

    functions_by_reference: dict[str, list[Rs485PinFunction]] = {}
    for pin, function in observed.pin_functions.items():
        reference, separator, number = pin.rpartition(".")
        if separator and reference and number:
            functions_by_reference.setdefault(reference.casefold(), []).append(
                Rs485PinFunction(pin=pin, number=number, function=function)
            )

    assignments = netlist_pin_net_index(observed)
    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    inventories: list[Rs485TransceiverPinInventory] = []
    for folded_reference, functions in sorted(functions_by_reference.items()):
        references = component_references.get(folded_reference, [])
        if len(references) != 1:
            continue
        reference = references[0]
        if reference.casefold() in dnp_references or not is_integrated_circuit_reference(reference):
            continue
        identity = explicit_rs485_transceiver_identity(observed, reference)
        native_numbers = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if identity is None or native_numbers is None:
            continue

        pin_numbers = tuple(sorted(number.casefold() for number in native_numbers))
        pin_functions = tuple(sorted(functions, key=lambda item: (item.pin.casefold(), item.pin)))
        try:
            inventories.append(
                Rs485TransceiverPinInventory(
                    observed=observed,
                    reference=reference,
                    identity_basis=identity,
                    pin_numbers=pin_numbers,
                    pin_functions=pin_functions,
                    net_assignments=assignments,
                )
            )
        except ValueError:
            continue
    return tuple(inventories)

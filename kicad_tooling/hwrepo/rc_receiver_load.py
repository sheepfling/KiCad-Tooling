"""Optional source-bound receiver identity for a reviewed RC termination."""

from __future__ import annotations

from collections.abc import Set as AbstractSet

from pydantic import model_validator

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_source_identity import component_identity_issues
from .model_primitives import Identifier, NonEmptyText, Reference, StrictModel
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    native_open_pins,
    netlist_pin_inventory_contains,
    netlist_pin_net_index,
)


class RcReceiverLoad(StrictModel):
    """Exact fitted receiver pin whose reviewed impedance supplies the load bound."""

    reference: Identifier
    pin: Reference
    expected_symbol: NonEmptyText
    expected_footprint: NonEmptyText
    expected_pin_function: NonEmptyText
    basis: NonEmptyText
    expected_part_id: Identifier | None = None

    @model_validator(mode="after")
    def pin_belongs_to_receiver(self) -> RcReceiverLoad:
        reference, separator, number = self.pin.rpartition(".")
        if not separator or not number or reference.casefold() != self.reference.casefold():
            raise ValueError("RC receiver pin must belong to its declared reference")
        return self


def rc_receiver_load_issues(
    load: RcReceiverLoad, filtered_net: str, observed: NetlistContract, dnp: AbstractSet[str]
) -> tuple[str, ...]:
    """Check native identity, population, pin function and exact filtered-node assignment."""
    issues = list(
        component_identity_issues(
            observed, load.reference, None, load.expected_symbol, load.expected_footprint
        )
    )
    if load.reference.casefold() in dnp:
        issues.append(f"RC receiver {load.reference} is marked DNP")
    component = lookup_unique_casefold(observed.components, load.reference)
    if load.expected_part_id is not None and (
        component is None or component.part_id != load.expected_part_id
    ):
        issues.append(f"RC receiver {load.reference} part ID does not match the reviewed load")
    if netlist_pin_inventory_contains(observed, load.pin) is not True:
        issues.append(f"RC receiver {load.pin} lacks unique native pin inventory")
    if load.pin.casefold() in native_open_pins(observed):
        issues.append(f"RC receiver {load.pin} is explicitly unconnected")
    function = lookup_unique_casefold(observed.pin_functions, load.pin)
    if function != load.expected_pin_function:
        issues.append(f"RC receiver {load.pin} function does not match the reviewed load")
    electrical_type = lookup_unique_casefold(observed.pin_electrical_types, load.pin)
    if electrical_type is None or electrical_type.casefold() != "input":
        issues.append(f"RC receiver {load.pin} must have native input electrical type")
    nets = netlist_pin_net_index(observed).get(load.pin.casefold(), frozenset())
    if {net.casefold() for net in nets} != {filtered_net.casefold()}:
        issues.append(f"RC receiver {load.pin} must connect to {filtered_net}")
    return tuple(issues)

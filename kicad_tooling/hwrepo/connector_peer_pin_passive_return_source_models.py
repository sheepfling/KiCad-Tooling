"""Typed source rows for passive-return connector peer findings."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .connector_pin_roles import is_return_function
from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class ConnectorFootprintPassiveReturnPeerSource(StrictModel):
    """One fitted alias pin and its native identity and net assignment."""

    pin: Reference
    symbol: NonEmptyText
    part_id: NonEmptyText | None
    value: NonEmptyText
    footprint: NonEmptyText
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText
    assigned_net: NetName
    inventory_pin_numbers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    is_dnp: bool

    @model_validator(mode="after")
    def native_identity_is_eligible(self) -> ConnectorFootprintPassiveReturnPeerSource:
        reference, separator, pin_number = self.pin.rpartition(".")
        inventory = tuple(item.casefold() for item in self.inventory_pin_numbers)
        if not separator or not reference or pin_number.casefold() not in inventory:
            raise ValueError("Passive-return peer pins must belong to their native inventory")
        if len(inventory) != len(set(inventory)):
            raise ValueError("Passive-return peer inventories must contain unique pin numbers")
        if self.part_id is not None or self.is_dnp:
            raise ValueError("Passive-return footprint aliases must be fitted and PART_ID-free")
        if not is_return_function(self.pin_function):
            raise ValueError("Passive-return peer sources need a native return function")
        if self.pin_electrical_type.strip().casefold() != "passive":
            raise ValueError("Passive-return peer sources need passive electrical types")
        return self


class ConnectorFootprintPassiveReturnCandidateSource(StrictModel):
    """Typed source facts needed to rebuild a passive-return divergence finding."""

    value: NonEmptyText
    footprint: NonEmptyText
    pin_number: NonEmptyText
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText
    peer_assignments: Annotated[
        tuple[ConnectorFootprintPassiveReturnPeerSource, ...], Field(min_length=2)
    ]
    common_anchor_pin_numbers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def candidate_facts_are_consistent(
        self,
    ) -> ConnectorFootprintPassiveReturnCandidateSource:
        peers = self.peer_assignments
        pins = tuple(item.pin for item in peers)
        references = tuple(item.pin.rpartition(".")[0].casefold() for item in peers)
        assignments = tuple(item.assigned_net for item in peers)
        inventory_sets = {
            frozenset(pin.casefold() for pin in item.inventory_pin_numbers) for item in peers
        }
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Passive-return peer assignments must be ordered by native pin")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Passive-return peer assignments must be unique")
        if len(set(references)) != len(references):
            raise ValueError("Passive-return candidates need one pin per connector")
        if any(
            item.pin.rpartition(".")[2].casefold() != self.pin_number.casefold()
            or item.value != self.value
            or item.footprint != self.footprint
            or item.pin_function.strip().casefold() != self.pin_function.strip().casefold()
            or item.pin_electrical_type.strip().casefold()
            != self.pin_electrical_type.strip().casefold()
            for item in peers
        ):
            raise ValueError("Passive-return peers must share the candidate identity and pin role")
        if len(inventory_sets) != 1 or self.pin_number.casefold() not in next(iter(inventory_sets)):
            raise ValueError("Passive-return aliases must retain one complete matching inventory")
        if len({item.symbol.casefold() for item in peers}) < 2:
            raise ValueError("Passive-return aliases must retain distinct native symbols")
        if len(set(assignments)) < 2:
            raise ValueError("Passive-return peers must retain different assigned nets")
        anchor_numbers = tuple(self.common_anchor_pin_numbers)
        if anchor_numbers != tuple(
            sorted(set(anchor_numbers), key=lambda item: (item.casefold(), item))
        ):
            raise ValueError("Passive-return anchor pin numbers must be unique and ordered")
        if any(
            anchor.casefold() not in next(iter(inventory_sets))
            or anchor.casefold() == self.pin_number.casefold()
            for anchor in anchor_numbers
        ):
            raise ValueError("Passive-return anchors must be other pins in the shared inventory")
        if not is_return_function(self.pin_function):
            raise ValueError("Passive-return candidates need a native return function")
        if self.pin_electrical_type.strip().casefold() != "passive":
            raise ValueError("Passive-return candidates need passive electrical types")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped passive-return peers need their reviewed comparison basis")
        if len(set(self.peer_assignment_basis)) != len(self.peer_assignment_basis):
            raise ValueError("Passive-return comparison basis entries must be unique")
        return self

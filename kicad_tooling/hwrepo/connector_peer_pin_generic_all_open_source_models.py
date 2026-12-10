"""Typed source rows for generic all-open connector peer findings."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .connector_peer_pin_report_source_primitives import (
    ConnectorGenericPeerPinElectricalType,
    ConnectorPeerPinIdentityBasis,
    ConnectorReviewedPinRole,
)
from .connector_pin_metadata import pin_function_is_generic
from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class ConnectorGenericPeerOpenPinSource(StrictModel):
    """Native metadata and open assignment retained for one peer contact."""

    pin: Reference
    assignments: tuple[NetName, ...]
    pin_function: str | None
    pin_electrical_type: ConnectorGenericPeerPinElectricalType
    symbol: NonEmptyText
    part_id: NonEmptyText | None
    value: str
    footprint: str
    inventory_pin_numbers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    observed_pin_numbers: tuple[NonEmptyText, ...]
    is_dnp: bool
    reviewed_role: ConnectorReviewedPinRole | None = None

    @model_validator(mode="after")
    def pin_source_is_open_and_in_scope(self) -> ConnectorGenericPeerOpenPinSource:
        if self.assignments:
            raise ValueError("Generic all-open peer source pins must remain unassigned")
        if not pin_function_is_generic(self.pin_function):
            raise ValueError("Generic all-open peer source pins need generic native functions")
        if self.reviewed_role in {"return", "supply"}:
            raise ValueError("Mapped return and supply pins are not generic all-open candidates")
        if self.is_dnp:
            raise ValueError("Generic all-open peer candidates must be fitted contacts")
        inventory_keys = tuple(item.casefold() for item in self.inventory_pin_numbers)
        observed_keys = tuple(item.casefold() for item in self.observed_pin_numbers)
        if len(inventory_keys) != len(set(inventory_keys)):
            raise ValueError("Connector source pin inventories must be unique")
        if len(observed_keys) != len(set(observed_keys)):
            raise ValueError("Observed connector pin numbers must be unique")
        if not set(observed_keys) <= set(inventory_keys):
            raise ValueError("Observed native pins must belong to the retained inventory")
        reference, _, pin_number = self.pin.rpartition(".")
        if not reference or pin_number.casefold() not in set(inventory_keys):
            raise ValueError("Generic all-open peer pin must belong to its retained inventory")
        return self


class ConnectorGenericPeerSharedAnchorSource(StrictModel):
    """One exact net shared by the same peer contacts as an open pin."""

    pins: Annotated[tuple[Reference, ...], Field(min_length=2)]
    net: NetName

    @model_validator(mode="after")
    def anchor_is_deterministic(self) -> ConnectorGenericPeerSharedAnchorSource:
        if len({pin.casefold() for pin in self.pins}) != len(self.pins):
            raise ValueError("Connector peer anchor pins must be unique")
        if self.pins != tuple(sorted(self.pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Connector peer anchor pins must be ordered by native reference")
        return self

    @property
    def display(self) -> str:
        return " / ".join(self.pins) + f" -> {self.net}"


class ConnectorGenericPeerAllOpenCandidateSource(StrictModel):
    """Source evidence needed to rebuild one generic all-open peer finding."""

    identity_basis: ConnectorPeerPinIdentityBasis
    identity: NonEmptyText
    pin_number: NonEmptyText
    pin_electrical_type: ConnectorGenericPeerPinElectricalType
    open_pins: Annotated[tuple[ConnectorGenericPeerOpenPinSource, ...], Field(min_length=2)]
    shared_anchors: Annotated[
        tuple[ConnectorGenericPeerSharedAnchorSource, ...], Field(min_length=1)
    ]
    peer_symbols: tuple[NonEmptyText, ...] = ()
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def source_rows_match_one_candidate(self) -> ConnectorGenericPeerAllOpenCandidateSource:
        pins = tuple(item.pin for item in self.open_pins)
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Generic all-open peer pins must be ordered by native reference")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Generic all-open peer source pins must be unique")
        references = tuple(pin.rpartition(".")[0] for pin in pins)
        reference_keys = tuple(reference.casefold() for reference in references)
        if not all(reference_keys) or len(set(reference_keys)) != len(reference_keys):
            raise ValueError("Generic all-open peer sources need one pin per connector")
        if any(pin.rpartition(".")[2].casefold() != self.pin_number.casefold() for pin in pins):
            raise ValueError("Generic all-open peer pins must share one pin number")
        if any(item.pin_electrical_type != self.pin_electrical_type for item in self.open_pins):
            raise ValueError("Generic all-open peer pins must share one electrical type")
        inventories = {
            frozenset(item.casefold() for item in source.inventory_pin_numbers)
            for source in self.open_pins
        }
        if len(inventories) != 1:
            raise ValueError("Generic all-open peers must retain the same pin inventory")
        symbols = tuple(
            sorted(
                {item.symbol for item in self.open_pins},
                key=lambda item: (item.casefold(), item),
            )
        )
        if self.identity_basis == "exact_symbol":
            if self.peer_symbols or any(
                item.symbol.casefold() != self.identity.casefold() for item in self.open_pins
            ):
                raise ValueError("Exact-symbol peer sources must match their symbol identity")
        else:
            peer_symbols = tuple(
                sorted(set(self.peer_symbols), key=lambda item: (item.casefold(), item))
            )
            if self.peer_symbols != peer_symbols or len(peer_symbols) < 2:
                raise ValueError("PART_ID peer symbols must be unique and deterministic")
            if not {item.casefold() for item in symbols} <= {
                item.casefold() for item in peer_symbols
            }:
                raise ValueError("PART_ID peer source symbols must belong to the retained group")
            if any(
                item.part_id is None or item.part_id.casefold() != self.identity.casefold()
                for item in self.open_pins
            ):
                raise ValueError("PART_ID peer source rows must match their identity")
            if len({(item.value, item.footprint) for item in self.open_pins}) != 1:
                raise ValueError("PART_ID peer source rows must share value and footprint")
        anchors = tuple(item.display for item in self.shared_anchors)
        expected_anchors = (
            tuple(sorted(anchors))
            if self.identity_basis == "part_id"
            else tuple(sorted(anchors, key=lambda item: (item.casefold(), item)))
        )
        if anchors != expected_anchors:
            raise ValueError("Generic all-open shared anchors must be ordered deterministically")
        for anchor in self.shared_anchors:
            anchor_references = tuple(pin.rpartition(".")[0].casefold() for pin in anchor.pins)
            anchor_numbers = {pin.rpartition(".")[2].casefold() for pin in anchor.pins}
            if (
                len(anchor_references) != len(reference_keys)
                or set(anchor_references) != set(reference_keys)
                or len(anchor_numbers) != 1
                or next(iter(anchor_numbers)) == self.pin_number.casefold()
            ):
                raise ValueError("Each shared anchor must cover the same peers on another pin")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped all-open peer sources require their review basis")
        return self

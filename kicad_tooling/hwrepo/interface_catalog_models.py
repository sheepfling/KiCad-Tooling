"""Typed project-authored interface catalog records."""

from __future__ import annotations

from pydantic import model_validator

from .connector_peer_pin_models import ConnectorPinRole
from .model_primitives import Identifier, NonEmptyText, StrictModel


class InterfacePin(StrictModel):
    number: NonEmptyText
    signal: NonEmptyText
    role: ConnectorPinRole | None = None
    direction: NonEmptyText
    voltage_domain: NonEmptyText
    mating: NonEmptyText
    orientation: NonEmptyText
    mechanical_clearance: NonEmptyText


class InterfaceRecord(StrictModel):
    id: Identifier
    revision: NonEmptyText
    pins: tuple[InterfacePin, ...]

    @model_validator(mode="after")
    def unique_pin_numbers(self) -> InterfaceRecord:
        if len({pin.number.casefold() for pin in self.pins}) != len(self.pins):
            raise ValueError("Interface pin numbers must be unique ignoring case")
        return self


class InterfacesCatalog(StrictModel):
    schema_version: NonEmptyText
    interfaces: tuple[InterfaceRecord, ...]

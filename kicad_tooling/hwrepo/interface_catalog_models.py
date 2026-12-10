"""Typed project interface catalog records."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import model_validator

from .connector_peer_pin_models import ConnectorPinRole
from .model_primitives import Digest, Identifier, NonEmptyText, RepositoryPath, StrictModel


@dataclass(frozen=True, slots=True)
class InterfaceCatalogSourceIdentity:
    """Exact repository path and digest of the current interface catalog."""

    path: RepositoryPath
    sha256: Digest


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
        if len({pin.number for pin in self.pins}) != len(self.pins):
            raise ValueError("Interface pin numbers must be unique")
        return self


class InterfacesCatalog(StrictModel):
    schema_version: NonEmptyText
    interfaces: tuple[InterfaceRecord, ...]

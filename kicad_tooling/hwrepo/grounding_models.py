"""Typed contracts for explicitly reviewed ground domains and return exceptions."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class GroundDomain(StrictModel):
    net: NetName
    pins: Annotated[tuple[Reference, ...], Field(min_length=1)]


class GroundingAnalysis(StrictModel):
    mode: Literal["required"] = "required"
    basis: NonEmptyText
    domains: Annotated[tuple[GroundDomain, ...], Field(min_length=1)]
    exempt_components: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    reviewed_return_exceptions: Mapping[NetName, NonEmptyText] = Field(default_factory=dict)
    reviewed_return_pin_exceptions: Mapping[Reference, NonEmptyText] = Field(default_factory=dict)
    reviewed_unclassified_pins: Mapping[Reference, NonEmptyText] = Field(default_factory=dict)
    connector_return_scope: Literal["all_reviewed_connector_return_pins"] | None = None

    @model_validator(mode="after")
    def distinct_domains(self) -> GroundingAnalysis:
        names = [domain.net for domain in self.domains]
        pins = [pin for domain in self.domains for pin in domain.pins]
        pin_keys = [pin.casefold() for pin in pins]
        exception_keys = [pin.casefold() for pin in self.reviewed_return_pin_exceptions]
        unclassified_keys = [pin.casefold() for pin in self.reviewed_unclassified_pins]
        if (
            len(set(names)) != len(names)
            or len(set(pin_keys)) != len(pin_keys)
            or len(set(exception_keys)) != len(exception_keys)
            or len(set(unclassified_keys)) != len(unclassified_keys)
        ):
            raise ValueError("Ground domains and their pins must be unique")
        if set(pin_keys) & set(exception_keys):
            raise ValueError("A return pin cannot be both assigned to a ground domain and excepted")
        if set(pin_keys) & set(unclassified_keys):
            raise ValueError("A ground-domain pin cannot also have an unclassified-role exception")
        if set(exception_keys) & set(unclassified_keys):
            raise ValueError("A pin cannot have both return and unclassified-role exceptions")
        if any(
            PurePosixPath(name).is_absolute() for name in (*names, *self.reviewed_return_exceptions)
        ):
            raise ValueError("Use net names without the leading slash, as in the native contract")
        if set(names) & set(self.reviewed_return_exceptions):
            raise ValueError("A return net cannot be both a ground domain and an exception")
        return self

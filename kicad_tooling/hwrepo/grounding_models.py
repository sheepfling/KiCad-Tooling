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

    @model_validator(mode="after")
    def exact_pin_references(self) -> GroundDomain:
        if any(pin.count(".") != 1 for pin in self.pins):
            raise ValueError("Ground domain pins must use exact reference.pin identifiers")
        return self


class GroundingAnalysis(StrictModel):
    mode: Literal["required"] = "required"
    basis: NonEmptyText
    require_complete_symbol_inventory: bool = Field(
        default=False, exclude_if=lambda value: not value
    )
    domains: Annotated[tuple[GroundDomain, ...], Field(min_length=1)]
    exempt_components: Mapping[Identifier, NonEmptyText] = Field(default_factory=dict)
    reviewed_return_exceptions: Mapping[NetName, NonEmptyText] = Field(default_factory=dict)

    @model_validator(mode="after")
    def distinct_domains(self) -> GroundingAnalysis:
        names = [domain.net for domain in self.domains]
        pins = [pin for domain in self.domains for pin in domain.pins]
        if len({name.casefold() for name in names}) != len(names) or len(
            {pin.casefold() for pin in pins}
        ) != len(pins):
            raise ValueError("Ground domains and their pins must be unique")
        if any(
            PurePosixPath(name).is_absolute() for name in (*names, *self.reviewed_return_exceptions)
        ):
            raise ValueError("Use net names without the leading slash, as in the native contract")
        exceptions = {name.casefold() for name in self.reviewed_return_exceptions}
        if len(exceptions) != len(self.reviewed_return_exceptions):
            raise ValueError("Reviewed return exceptions must have unique net names")
        if {name.casefold() for name in names} & exceptions:
            raise ValueError("A return net cannot be both a ground domain and an exception")
        return self

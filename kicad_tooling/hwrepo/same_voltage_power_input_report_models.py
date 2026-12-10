"""Typed source rows for same-voltage component supply-input reviews."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .connector_pin_roles import power_function_key
from .model_primitives import Digest, NetName, NonEmptyText, Reference, StrictModel


class SameVoltagePowerInputAssignmentSource(StrictModel):
    """One exact native function and net assignment used by the split-domain review."""

    pin: Reference
    native_function: Annotated[str, Field(min_length=1)]
    function_key: NonEmptyText
    net: NetName


class SameVoltagePowerInputSplitSource(StrictModel):
    """Source identity and complete assigned supply pins for one fitted component."""

    reference: Reference
    symbol: Annotated[str, Field(min_length=1)]
    nominal_voltage: NonEmptyText
    netlist_sha256: Digest | None
    assignments: Annotated[tuple[SameVoltagePowerInputAssignmentSource, ...], Field(min_length=2)]

    @model_validator(mode="after")
    def assignments_describe_distinct_supply_inputs(self) -> SameVoltagePowerInputSplitSource:
        pins = tuple(item.pin for item in self.assignments)
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Same-voltage power-input source pins must be unique")
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Same-voltage power-input source pins must be ordered")
        if any(pin.rpartition(".")[0].casefold() != self.reference.casefold() for pin in pins):
            raise ValueError("Same-voltage power-input pins must belong to their component")
        function_keys = tuple(item.function_key.casefold() for item in self.assignments)
        if len(set(function_keys)) != len(function_keys):
            raise ValueError("Same-voltage power-input functions must be distinct")
        if any(
            power_function_key(item.native_function) != item.function_key
            for item in self.assignments
        ):
            raise ValueError("Same-voltage power-input function keys must match native functions")
        if len({item.net for item in self.assignments}) < 2:
            raise ValueError("Same-voltage power-input sources require separate assigned nets")
        return self

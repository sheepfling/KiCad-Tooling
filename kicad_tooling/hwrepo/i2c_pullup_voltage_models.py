"""Typed coverage evidence for reviewed I2C pull-up voltage limits."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class I2cPullupSupplyLabelContext(StrictModel):
    """Explicit native labels that provide voltage-review context only."""

    endpoint_pin: Reference
    supply_net: NetName
    pullup_rail: NetName

    @model_validator(mode="after")
    def labels_are_distinct(self) -> I2cPullupSupplyLabelContext:
        if self.supply_net.casefold() == self.pullup_rail.casefold():
            raise ValueError("I2C supply-label context requires different net labels")
        return self


class I2cPullupVoltageCoverageEntry(StrictModel):
    """Coverage for one fitted I2C endpoint line with a visible local pull-up."""

    status: Literal["COVERED", "OPEN"]
    bus_id: Identifier | None = None
    sda_net: NetName
    scl_net: NetName
    line: Literal["SDA", "SCL"]
    signal_net: NetName
    pullup_rails: tuple[NetName, ...]
    endpoint_pins: tuple[Reference, ...]
    covered_input_pins: tuple[Reference, ...] = ()
    missing_input_pins: tuple[Reference, ...] = ()
    supply_label_contexts: tuple[I2cPullupSupplyLabelContext, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def endpoint_scope_is_consistent(self) -> I2cPullupVoltageCoverageEntry:
        if self.sda_net.casefold() == self.scl_net.casefold():
            raise ValueError("I2C voltage coverage requires distinct SDA and SCL nets")
        expected_signal_net = self.sda_net if self.line == "SDA" else self.scl_net
        if self.signal_net.casefold() != expected_signal_net.casefold():
            raise ValueError("I2C voltage coverage line must match its signal net")
        for values, label in (
            (self.pullup_rails, "pull-up rails"),
            (self.endpoint_pins, "endpoint pins"),
            (self.covered_input_pins, "covered pins"),
            (self.missing_input_pins, "missing pins"),
        ):
            if len({value.casefold() for value in values}) != len(values):
                raise ValueError(f"I2C voltage coverage {label} must be unique")
        if not self.pullup_rails or not self.endpoint_pins:
            raise ValueError("I2C voltage coverage needs a visible rail and fitted endpoint")
        endpoint_keys = {pin.casefold() for pin in self.endpoint_pins}
        covered_keys = {pin.casefold() for pin in self.covered_input_pins}
        missing_keys = {pin.casefold() for pin in self.missing_input_pins}
        if covered_keys - endpoint_keys or missing_keys - endpoint_keys:
            raise ValueError("I2C voltage coverage pin sets must be observed endpoints")
        if covered_keys & missing_keys or covered_keys | missing_keys != endpoint_keys:
            raise ValueError("I2C voltage coverage must partition every observed endpoint")
        if self.status == "COVERED" and self.supply_label_contexts:
            raise ValueError("Covered I2C voltage entries cannot carry open-review label context")
        context_keys = {
            (
                item.endpoint_pin.casefold(),
                item.supply_net.casefold(),
                item.pullup_rail.casefold(),
            )
            for item in self.supply_label_contexts
        }
        if len(context_keys) != len(self.supply_label_contexts):
            raise ValueError("I2C supply-label contexts must be unique")
        if context_keys and not {key[0] for key in context_keys} <= endpoint_keys:
            raise ValueError("I2C supply-label contexts must name observed endpoint pins")
        if self.status == "COVERED" and (self.bus_id is None or self.issues or missing_keys):
            raise ValueError("Covered I2C voltage entries need a complete authored input map")
        if self.status == "OPEN" and not self.issues:
            raise ValueError("Open I2C voltage entries must explain missing coverage")
        return self

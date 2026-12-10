"""Typed native source rows for named connector all-open findings."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .connector_footprint_peer_pin_types import SIGNAL_ELECTRICAL_TYPES
from .connector_pin_metadata import pin_function_is_generic
from .connector_pin_roles import is_named_supply_function, is_return_function
from .model_primitives import NetName, NonEmptyText, Reference, StrictModel

ConnectorFootprintAllOpenKind: TypeAlias = Literal[
    "power_input", "power_output", "signal", "passive_supply"
]
ConnectorFootprintAllOpenRuleId: TypeAlias = Literal[
    "connector.footprint_named_power_input_all_open",
    "connector.footprint_named_power_output_all_open",
    "connector.footprint_named_signal_all_open",
    "connector.footprint_passive_supply_all_open",
]


class ConnectorFootprintAllOpenPeerSource(StrictModel):
    """Exact native component, pin metadata, inventory, and open assignment."""

    pin: Reference
    assignments: tuple[NetName, ...]
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText
    symbol: NonEmptyText
    part_id: NonEmptyText | None
    value: NonEmptyText
    footprint: NonEmptyText
    inventory_pin_numbers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    observed_pin_numbers: tuple[NonEmptyText, ...]
    is_dnp: bool

    @model_validator(mode="after")
    def native_peer_is_open_and_fitted(self) -> ConnectorFootprintAllOpenPeerSource:
        if self.assignments:
            raise ValueError("Named all-open peer pins must remain unassigned")
        if self.part_id is not None or self.is_dnp:
            raise ValueError("Footprint-alias all-open peers must be fitted and PART_ID-free")
        if pin_function_is_generic(self.pin_function):
            raise ValueError("Named all-open peer pins need specific native functions")
        inventory = tuple(item.casefold() for item in self.inventory_pin_numbers)
        observed = tuple(item.casefold() for item in self.observed_pin_numbers)
        if len(inventory) != len(set(inventory)):
            raise ValueError("Named all-open peer inventories need unique native pins")
        if observed != tuple(sorted(set(observed))) or not set(observed) <= set(inventory):
            raise ValueError("Observed named all-open pins must belong to native inventory")
        reference, separator, pin_number = self.pin.rpartition(".")
        if (
            not separator
            or not reference
            or pin_number.casefold() not in set(inventory)
            or pin_number.casefold() not in set(observed)
        ):
            raise ValueError("Named all-open pins must belong to retained native inventory")
        return self


class ConnectorFootprintAllOpenAnchorAssignmentSource(StrictModel):
    """One connector peer's native assignment for a shared anchor pin."""

    pin: Reference
    net: NetName


class ConnectorFootprintAllOpenAnchorSource(StrictModel):
    """The exact shared net assignment that anchors an all-open comparison."""

    pin_number: NonEmptyText
    assignments: Annotated[
        tuple[ConnectorFootprintAllOpenAnchorAssignmentSource, ...], Field(min_length=2)
    ]

    @model_validator(mode="after")
    def anchor_is_shared_and_ordered(self) -> ConnectorFootprintAllOpenAnchorSource:
        pins = tuple(item.pin for item in self.assignments)
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Named all-open anchor peers must be ordered by native reference")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Named all-open anchors need one pin per connector")
        if any(
            item.pin.rpartition(".")[2].casefold() != self.pin_number.casefold()
            for item in self.assignments
        ):
            raise ValueError("Named all-open anchor rows must share the recorded pin number")
        if len({item.net for item in self.assignments}) != 1:
            raise ValueError("Named all-open anchors must retain one exact shared native net")
        return self


class ConnectorFootprintAllOpenCandidateSource(StrictModel):
    """Source facts needed to rebuild one named footprint all-open finding."""

    rule_id: ConnectorFootprintAllOpenRuleId
    value: NonEmptyText
    footprint: NonEmptyText
    pin_number: NonEmptyText
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText
    peer_assignments: Annotated[
        tuple[ConnectorFootprintAllOpenPeerSource, ...], Field(min_length=2)
    ]
    shared_anchors: Annotated[
        tuple[ConnectorFootprintAllOpenAnchorSource, ...], Field(min_length=1)
    ]
    peer_assignment_group: NonEmptyText | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def source_rows_match_one_named_open_candidate(
        self,
    ) -> ConnectorFootprintAllOpenCandidateSource:
        peers = self.peer_assignments
        pins = tuple(item.pin for item in peers)
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Named all-open peer rows must be ordered by native pin")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Named all-open peer pins must be unique")
        references = tuple(pin.rpartition(".")[0].casefold() for pin in pins)
        if not all(references) or len(set(references)) != len(references):
            raise ValueError("Named all-open peers need one pin per connector")
        if any(pin.rpartition(".")[2].casefold() != self.pin_number.casefold() for pin in pins):
            raise ValueError("Named all-open peer pins must share the candidate pin number")
        if any(
            item.value.strip().casefold() != self.value.strip().casefold()
            or item.footprint.strip().casefold() != self.footprint.strip().casefold()
            or item.pin_function.strip().casefold() != self.pin_function.strip().casefold()
            or item.pin_electrical_type.strip().casefold()
            != self.pin_electrical_type.strip().casefold()
            for item in peers
        ):
            raise ValueError("Named all-open peers must share candidate identity and native role")
        inventories = {
            frozenset(pin.casefold() for pin in item.inventory_pin_numbers) for item in peers
        }
        if len(inventories) != 1 or self.pin_number.casefold() not in next(iter(inventories)):
            raise ValueError("Named all-open peers need one complete matching native inventory")
        if len({item.symbol.casefold() for item in peers}) < 2:
            raise ValueError("Footprint aliases must retain distinct native symbols")

        anchors = tuple(item.pin_number for item in self.shared_anchors)
        if anchors != tuple(sorted(set(anchors), key=lambda item: (item.casefold(), item))) or len(
            {anchor.casefold() for anchor in anchors}
        ) != len(anchors):
            raise ValueError("Named all-open anchors must be unique and ordered")
        inventory = next(iter(inventories))
        if any(
            anchor.casefold() not in inventory or anchor.casefold() == self.pin_number.casefold()
            for anchor in anchors
        ):
            raise ValueError("Named all-open anchors must be other pins in the shared inventory")
        peer_references = tuple(pin.rpartition(".")[0].casefold() for pin in pins)
        if any(
            tuple(item.pin.rpartition(".")[0].casefold() for item in anchor.assignments)
            != peer_references
            for anchor in self.shared_anchors
        ):
            raise ValueError("Each named all-open anchor must cover every candidate peer")
        if any(
            len({assignment.net for assignment in anchor.assignments}) != 1
            for anchor in self.shared_anchors
        ):
            raise ValueError("Each named all-open anchor must retain one common native net")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped named all-open peers require their reviewed comparison basis")
        if len(set(self.peer_assignment_basis)) != len(self.peer_assignment_basis):
            raise ValueError("Named all-open comparison basis entries must be unique")

        electrical_type = self.pin_electrical_type.strip().casefold()
        if self.rule_id == "connector.footprint_named_power_input_all_open":
            valid_role = electrical_type == "power_in"
        elif self.rule_id == "connector.footprint_named_power_output_all_open":
            valid_role = electrical_type == "power_out"
        elif self.rule_id == "connector.footprint_named_signal_all_open":
            valid_role = electrical_type in SIGNAL_ELECTRICAL_TYPES
        else:
            valid_role = electrical_type == "passive" and is_named_supply_function(
                self.pin_function
            )
        if not valid_role or is_return_function(self.pin_function):
            raise ValueError("Named all-open rule must match its native electrical role")
        if (
            self.rule_id != "connector.footprint_passive_supply_all_open"
            and is_named_supply_function(self.pin_function)
        ):
            raise ValueError("Named all-open signal and power rules cannot capture supply pins")
        return self

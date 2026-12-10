"""Typed source rows for connector footprint named-divergence findings."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .connector_footprint_peer_pin_types import SIGNAL_ELECTRICAL_TYPES
from .connector_pin_metadata import pin_function_is_generic
from .connector_pin_roles import is_named_supply_function, is_return_function
from .model_primitives import NetName, NonEmptyText, Reference, StrictModel

ConnectorFootprintNamedDivergenceReportRuleId: TypeAlias = Literal[
    "connector.footprint_named_power_input_assignment_divergence",
    "connector.footprint_named_power_output_assignment_divergence",
    "connector.footprint_named_signal_assignment_divergence",
    "connector.footprint_named_passive_assignment_divergence",
    "connector.footprint_passive_supply_assignment_divergence",
]

_RULE_ELECTRICAL_TYPES: Mapping[ConnectorFootprintNamedDivergenceReportRuleId, frozenset[str]] = (
    MappingProxyType(
        {
            "connector.footprint_named_power_input_assignment_divergence": frozenset({"power_in"}),
            "connector.footprint_named_power_output_assignment_divergence": frozenset(
                {"power_out"}
            ),
            "connector.footprint_named_signal_assignment_divergence": SIGNAL_ELECTRICAL_TYPES,
            "connector.footprint_named_passive_assignment_divergence": frozenset({"passive"}),
            "connector.footprint_passive_supply_assignment_divergence": frozenset({"passive"}),
        }
    )
)
_PASSIVE_SUPPLY_RULE_ID = "connector.footprint_passive_supply_assignment_divergence"


class ConnectorFootprintNamedDivergencePeerSource(StrictModel):
    """One fitted footprint-alias pin and its exact native identity and net."""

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
    def native_identity_is_eligible(self) -> ConnectorFootprintNamedDivergencePeerSource:
        reference, separator, pin_number = self.pin.rpartition(".")
        inventory = tuple(item.casefold() for item in self.inventory_pin_numbers)
        if not separator or not reference or pin_number.casefold() not in inventory:
            raise ValueError("Named-divergence pins must belong to their native inventory")
        if len(inventory) != len(set(inventory)):
            raise ValueError("Named-divergence peer inventories need unique pin numbers")
        if self.part_id is not None or self.is_dnp:
            raise ValueError("Footprint-alias named divergences require fitted PART_ID-free peers")
        return self


class ConnectorFootprintNamedDivergenceCandidateSource(StrictModel):
    """Source facts needed to rebuild one named footprint-alias finding."""

    rule_id: ConnectorFootprintNamedDivergenceReportRuleId
    value: NonEmptyText
    footprint: NonEmptyText
    pin_number: NonEmptyText
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText
    peer_assignments: Annotated[
        tuple[ConnectorFootprintNamedDivergencePeerSource, ...], Field(min_length=2)
    ]
    common_anchor_pin_numbers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    peer_assignment_group: NonEmptyText | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def source_facts_are_consistent(
        self,
    ) -> ConnectorFootprintNamedDivergenceCandidateSource:
        peers = self.peer_assignments
        pins = tuple(item.pin for item in peers)
        references = tuple(item.pin.rpartition(".")[0].casefold() for item in peers)
        inventories = {
            frozenset(pin.casefold() for pin in item.inventory_pin_numbers) for item in peers
        }
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Named-divergence peer assignments must be ordered by native pin")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Named-divergence peer assignments must be unique")
        if len(set(references)) != len(references):
            raise ValueError("Named-divergence candidates need one pin per connector")
        if any(
            item.pin.rpartition(".")[2].casefold() != self.pin_number.casefold()
            or item.value != self.value
            or item.footprint != self.footprint
            or item.pin_function.strip().casefold() != self.pin_function.strip().casefold()
            or item.pin_electrical_type.strip().casefold()
            != self.pin_electrical_type.strip().casefold()
            for item in peers
        ):
            raise ValueError("Named-divergence peers must share the candidate identity and role")
        if len(inventories) != 1 or self.pin_number.casefold() not in next(iter(inventories)):
            raise ValueError("Named-divergence peers need one complete matching inventory")
        if len({item.symbol.casefold() for item in peers}) < 2:
            raise ValueError("Footprint aliases must retain distinct native symbols")
        if len({item.assigned_net for item in peers}) < 2:
            raise ValueError("Named-divergence peers must retain different assigned nets")

        anchors = self.common_anchor_pin_numbers
        if anchors != tuple(sorted(set(anchors), key=lambda item: (item.casefold(), item))):
            raise ValueError("Named-divergence anchors must be unique and ordered")
        inventory = next(iter(inventories))
        if any(
            anchor.casefold() not in inventory or anchor.casefold() == self.pin_number.casefold()
            for anchor in anchors
        ):
            raise ValueError("Named-divergence anchors must be other pins in the shared inventory")

        normalized_type = self.pin_electrical_type.strip().casefold()
        if normalized_type not in _RULE_ELECTRICAL_TYPES[self.rule_id]:
            raise ValueError("Named-divergence rule must match native electrical type")
        if pin_function_is_generic(self.pin_function) or is_return_function(self.pin_function):
            raise ValueError("Named-divergence reports require an explicit non-return function")
        is_supply = is_named_supply_function(self.pin_function)
        if is_supply != (self.rule_id == _PASSIVE_SUPPLY_RULE_ID):
            raise ValueError("Named passive-supply findings must match their native pin function")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped named-divergence peers require their review basis")
        if len(set(self.peer_assignment_basis)) != len(self.peer_assignment_basis):
            raise ValueError("Named-divergence comparison basis entries must be unique")
        return self

"""Typed native source rows for named connector open-outlier report replay."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .connector_footprint_named_open_types import ConnectorNamedOpenRuleId
from .connector_footprint_peer_pin_types import SIGNAL_ELECTRICAL_TYPES
from .connector_pin_metadata import pin_function_is_generic
from .connector_pin_roles import is_named_supply_function, is_return_function
from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class ConnectorFootprintNamedOpenPinMetadataSource(StrictModel):
    """Native function and electrical type for one inventoried pin."""

    pin_number: NonEmptyText
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText


class ConnectorFootprintNamedOpenPeerSource(StrictModel):
    """One fitted footprint-alias peer with complete inventory and target assignment."""

    reference: Reference
    assignments: tuple[NetName, ...]
    symbol: NonEmptyText
    value: NonEmptyText
    footprint: NonEmptyText
    part_id: NonEmptyText | None
    inventory_pin_numbers: Annotated[tuple[NonEmptyText, ...], Field(min_length=1)]
    observed_pin_numbers: tuple[NonEmptyText, ...]
    pin_metadata: Annotated[
        tuple[ConnectorFootprintNamedOpenPinMetadataSource, ...], Field(min_length=1)
    ]
    is_dnp: bool

    @model_validator(mode="after")
    def peer_metadata_matches_inventory(self) -> ConnectorFootprintNamedOpenPeerSource:
        inventory = tuple(item.casefold() for item in self.inventory_pin_numbers)
        metadata_numbers = tuple(item.pin_number.casefold() for item in self.pin_metadata)
        observed = tuple(item.casefold() for item in self.observed_pin_numbers)
        if len(inventory) != len(set(inventory)):
            raise ValueError("Named open peer inventories must contain unique native pins")
        if set(metadata_numbers) != set(inventory) or len(metadata_numbers) != len(inventory):
            raise ValueError("Named open peer metadata must cover its complete pin inventory")
        if (
            not set(observed) <= set(inventory)
            or len(observed) != len(set(observed))
            or not set(metadata_numbers) <= set(observed)
        ):
            raise ValueError("Observed named open peer pins must belong to its inventory")
        if self.part_id is not None or self.is_dnp:
            raise ValueError("Named open footprint aliases must be fitted and PART_ID-free")
        reference, separator, _pin_number = self.reference.rpartition(".")
        if separator or not self.reference or "." in reference:
            raise ValueError("Named open peer identity must be a component reference")
        return self


class ConnectorFootprintNamedOpenAnchorAssignmentSource(StrictModel):
    """One peer's exact native net assignment for a common anchor pin."""

    pin: Reference
    net: NetName


class ConnectorFootprintNamedOpenAnchorSource(StrictModel):
    """Exact common-net assignments that anchor one named open-outlier group."""

    pin_number: NonEmptyText
    assignments: Annotated[
        tuple[ConnectorFootprintNamedOpenAnchorAssignmentSource, ...], Field(min_length=2)
    ]

    @model_validator(mode="after")
    def anchor_is_shared_and_ordered(self) -> ConnectorFootprintNamedOpenAnchorSource:
        pins = tuple(item.pin for item in self.assignments)
        references = tuple(item.pin.rpartition(".")[0] for item in self.assignments)
        if pins != tuple(sorted(pins)):
            raise ValueError("Named open anchor assignments must follow native pin order")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Named open anchor pins must be unique")
        if len({reference.casefold() for reference in references}) != len(references):
            raise ValueError("Named open anchors need one assignment per peer")
        if any(pin.rpartition(".")[2].casefold() != self.pin_number.casefold() for pin in pins):
            raise ValueError("Named open anchor assignments must share their pin number")
        if len({item.net for item in self.assignments}) != 1:
            raise ValueError("Named open anchors must retain one exact common native net")
        return self


class ConnectorFootprintNamedOpenCandidateSource(StrictModel):
    """Native source facts needed to rebuild one named open-outlier candidate."""

    rule_id: ConnectorNamedOpenRuleId
    value: NonEmptyText
    footprint: NonEmptyText
    pin_number: NonEmptyText
    pin_function: NonEmptyText
    pin_electrical_type: NonEmptyText
    peers: Annotated[tuple[ConnectorFootprintNamedOpenPeerSource, ...], Field(min_length=2)]
    symbols: Annotated[tuple[NonEmptyText, ...], Field(min_length=2)]
    common_anchors: Annotated[
        tuple[ConnectorFootprintNamedOpenAnchorSource, ...], Field(min_length=1)
    ]
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def source_rows_match_one_named_open_candidate(
        self,
    ) -> ConnectorFootprintNamedOpenCandidateSource:
        peers = self.peers
        references = tuple(item.reference for item in peers)
        if references != tuple(sorted(references)):
            raise ValueError("Named open peers must be ordered by native reference")
        if len({reference.casefold() for reference in references}) != len(references):
            raise ValueError("Named open peer references must be unique")
        if tuple(self.symbols) != tuple(
            sorted({item.symbol for item in peers}, key=lambda value: (value.casefold(), value))
        ):
            raise ValueError("Named open symbols must match the ordered native peers")
        if len({item.symbol.casefold() for item in peers}) < 2:
            raise ValueError("Named open peers must retain distinct native symbols")
        if any(
            item.value.strip().casefold() != self.value.strip().casefold()
            or item.footprint.strip().casefold() != self.footprint.strip().casefold()
            for item in peers
        ):
            raise ValueError("Named open peers must share their value and footprint")
        inventories = {
            frozenset(item.casefold() for item in peer.inventory_pin_numbers) for peer in peers
        }
        if len(inventories) != 1:
            raise ValueError("Named open peers must retain one complete matching pin inventory")
        inventory = next(iter(inventories))
        if self.pin_number.casefold() not in inventory:
            raise ValueError("Named open target pin must belong to the matching inventory")
        if any(
            self.pin_number.casefold()
            not in {number.casefold() for number in peer.observed_pin_numbers}
            for peer in peers
        ):
            raise ValueError("Named open target pin must be natively observed on each peer")
        metadata_by_peer = tuple(
            {
                item.pin_number.casefold(): (
                    item.pin_function.strip().casefold(),
                    item.pin_electrical_type.strip().casefold(),
                )
                for item in peer.pin_metadata
            }
            for peer in peers
        )
        if any(metadata != metadata_by_peer[0] for metadata in metadata_by_peer[1:]):
            raise ValueError("Named open peers must retain matching complete pin metadata")
        target_metadata = metadata_by_peer[0][self.pin_number.casefold()]
        if target_metadata != (
            self.pin_function.strip().casefold(),
            self.pin_electrical_type.strip().casefold(),
        ):
            raise ValueError("Named open target metadata must match each native peer")
        target_assignments = tuple(peer.assignments for peer in peers)
        if (
            any(len(assignments) > 1 for assignments in target_assignments)
            or not any(assignments for assignments in target_assignments)
            or all(target_assignments)
        ):
            raise ValueError("Named open peers must retain assigned and unassigned target rows")
        if len({net for assignments in target_assignments for net in assignments}) != 1:
            raise ValueError("Named open peers must share one exact assigned target net")

        expected_anchor_numbers = tuple(anchor.pin_number for anchor in self.common_anchors)
        if expected_anchor_numbers != tuple(sorted(set(expected_anchor_numbers))):
            raise ValueError("Named open common anchors must be unique and ordered")
        peer_references = {reference.casefold() for reference in references}
        for anchor in self.common_anchors:
            assignments = anchor.assignments
            anchor_references = {item.pin.rpartition(".")[0].casefold() for item in assignments}
            if (
                anchor.pin_number.casefold() == self.pin_number.casefold()
                or anchor.pin_number.casefold() not in inventory
                or anchor_references != peer_references
            ):
                raise ValueError(
                    "Named open anchors must cover these peers on another inventory pin"
                )

        expected_types, passive_supply = _rule_role(self.rule_id)
        electrical_type = self.pin_electrical_type.strip().casefold()
        if (
            electrical_type not in expected_types
            or pin_function_is_generic(self.pin_function)
            or is_return_function(self.pin_function)
            or (is_named_supply_function(self.pin_function) and not passive_supply)
            or (passive_supply and not is_named_supply_function(self.pin_function))
        ):
            raise ValueError("Named open rule must match its native electrical role")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped named open peers require their reviewed comparison basis")
        if len(set(self.peer_assignment_basis)) != len(self.peer_assignment_basis):
            raise ValueError("Named open comparison basis entries must be unique")
        return self


def _rule_role(rule_id: ConnectorNamedOpenRuleId) -> tuple[frozenset[str], bool]:
    """Return electrical types and passive-supply ownership for a named-open rule."""
    if rule_id == "connector.footprint_named_power_input_open_outlier":
        return frozenset({"power_in"}), False
    if rule_id == "connector.footprint_named_power_output_open_outlier":
        return frozenset({"power_out"}), False
    if rule_id == "connector.footprint_named_signal_input_open_outlier":
        return frozenset({"input"}), False
    if rule_id == "connector.footprint_named_signal_output_open_outlier":
        return frozenset({"output"}), False
    if rule_id == "connector.footprint_named_passive_open_outlier":
        return frozenset({"passive"}), False
    if rule_id == "connector.footprint_named_signal_mode_dependent_open_outlier":
        return SIGNAL_ELECTRICAL_TYPES - frozenset({"input", "output"}), False
    return frozenset({"passive"}), True

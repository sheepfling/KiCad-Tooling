"""Typed requirements and evidence for connector return-contact distribution."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import Field, field_serializer, field_validator, model_validator

from .connector_distribution_net_validation import (
    distribution_net_minimum_failed,
    validate_distribution_net_counts,
)
from .connector_required_contact_nets import required_contact_net_mismatches
from .connector_return_ratio import (
    connected_return_minimum_failed,
    required_return_contacts,
    return_ratio_count,
    signal_to_return_ratio,
)
from .model_primitives import (
    Digest,
    ElectricalPositive,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    Reference,
    StrictModel,
)


class ConnectorReturnDistributionRequirement(StrictModel):
    """Project-owned signal/return contact ratio for one reviewed interface."""

    id: Identifier
    interface_id: Identifier
    minimum_signal_pin_count: Annotated[int, Field(ge=1)]
    maximum_signal_to_return_ratio: ElectricalPositive
    count_connected_returns_for_ratio: bool = Field(default=False, exclude_if=lambda v: not v)
    minimum_connected_return_pins: NonNegativeCount | None = None
    allowed_return_nets: tuple[NetName, ...] = ()
    required_return_pin_nets: Mapping[NonEmptyText, NetName] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    required_supply_pin_nets: Mapping[NonEmptyText, NetName] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    minimum_connected_supply_pins: NonNegativeCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    allowed_supply_nets: tuple[NetName, ...] = Field(default=(), exclude_if=lambda v: not v)
    require_common_supply_net: bool = Field(default=False, exclude_if=lambda v: not v)
    shared_supply_group: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
    require_shared_supply_net: bool = Field(default=False, exclude_if=lambda v: not v)
    expected_supply_connectors: tuple[Identifier, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )
    minimum_supply_pins_by_net: Mapping[NetName, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    minimum_return_pins_by_net: Mapping[NetName, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    require_common_return_net: bool = False
    require_shared_return_net: bool = False
    include_below_scope_in_shared_return: bool = Field(default=False, exclude_if=lambda v: not v)
    shared_return_group: Identifier | None = None
    expected_shared_connectors: tuple[Identifier, ...] = ()
    basis: NonEmptyText

    @field_validator("minimum_supply_pins_by_net", "minimum_return_pins_by_net")
    @classmethod
    def freeze_supply_minimums(cls, minimums: Mapping[str, int]) -> Mapping[str, int]:
        return MappingProxyType(dict(minimums))

    @field_serializer("minimum_supply_pins_by_net", "minimum_return_pins_by_net")
    def serialize_supply_minimums(self, minimums: Mapping[str, int]) -> dict[str, int]:
        return dict(minimums)

    @model_validator(mode="after")
    def valid_return_nets(self) -> ConnectorReturnDistributionRequirement:
        if self.allowed_return_nets and not set(self.minimum_return_pins_by_net) <= set(
            self.allowed_return_nets
        ):
            raise ValueError("Required return minima must use allowed return nets")
        if self.allowed_supply_nets and not set(self.minimum_supply_pins_by_net) <= set(
            self.allowed_supply_nets
        ):
            raise ValueError("Required supply minima must use allowed supply nets")
        if self.require_common_supply_net and not self.minimum_connected_supply_pins:
            raise ValueError(
                "Common supply net review requires a positive connected-supply minimum"
            )
        if self.require_shared_supply_net and not self.require_common_supply_net:
            raise ValueError("Shared supply review requires common supply net review")
        if (
            self.shared_supply_group is not None or self.expected_supply_connectors
        ) and not self.require_shared_supply_net:
            raise ValueError("Supply group and inventory require shared supply review")
        if len({ref.casefold() for ref in self.expected_supply_connectors}) != len(
            self.expected_supply_connectors
        ):
            raise ValueError("Expected supply connectors must be unique")
        if len(set(self.allowed_supply_nets)) != len(self.allowed_supply_nets):
            raise ValueError("Allowed supply nets must be unique")
        if self.allowed_supply_nets and not self.minimum_connected_supply_pins:
            raise ValueError("Allowed supply nets require a positive connected-supply minimum")
        if self.allowed_supply_nets and any(
            net not in self.allowed_supply_nets for net in self.required_supply_pin_nets.values()
        ):
            raise ValueError("Required supply pin nets must be allowed supply nets")
        if len({pin.casefold() for pin in self.required_supply_pin_nets}) != len(
            self.required_supply_pin_nets
        ):
            raise ValueError("Required supply interface pins must be unique")
        if {pin.casefold() for pin in self.required_supply_pin_nets} & {
            pin.casefold() for pin in self.required_return_pin_nets
        }:
            raise ValueError("Required supply and return interface pins must be disjoint")
        if len({pin.casefold() for pin in self.required_return_pin_nets}) != len(
            self.required_return_pin_nets
        ):
            raise ValueError("Required return interface pins must be unique")
        if self.allowed_return_nets and any(
            net not in self.allowed_return_nets for net in self.required_return_pin_nets.values()
        ):
            raise ValueError("Required return pin nets must be allowed return nets")
        if len(set(self.allowed_return_nets)) != len(self.allowed_return_nets):
            raise ValueError("Allowed return nets must be unique")
        if self.require_common_return_net and not self.minimum_connected_return_pins:
            raise ValueError(
                "Common return net review requires a positive connected-return minimum"
            )
        if self.require_shared_return_net and not self.require_common_return_net:
            raise ValueError("Shared return net review requires common return net review")
        if self.include_below_scope_in_shared_return and not self.require_shared_return_net:
            raise ValueError("Below-scope shared return review requires shared return net review")
        if self.shared_return_group is not None and not self.require_shared_return_net:
            raise ValueError("A shared return group requires shared return net review")
        if self.expected_shared_connectors and not self.require_shared_return_net:
            raise ValueError("Expected shared connectors require shared return net review")
        if len({ref.casefold() for ref in self.expected_shared_connectors}) != len(
            self.expected_shared_connectors
        ):
            raise ValueError("Expected shared connectors must be unique")
        if self.allowed_return_nets and not self.minimum_connected_return_pins:
            raise ValueError("Allowed return nets require a positive connected-return minimum")
        return self


class ConnectorReturnDistributionMap(StrictModel):
    """Opt-in thresholds for explicitly role-classified interfaces."""

    requirements: Annotated[tuple[ConnectorReturnDistributionRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_requirements(self) -> ConnectorReturnDistributionMap:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Connector return-distribution IDs must be unique")
        interfaces = [item.interface_id.casefold() for item in self.requirements]
        if len(set(interfaces)) != len(interfaces):
            raise ValueError("Connector return-distribution interfaces must be unique")
        return self


class ConnectorReturnDistributionEntry(StrictModel):
    """Role counts and threshold result for one mapped connector instance."""

    id: Identifier
    connector_reference: Identifier | None = None
    interface_id: Identifier
    status: Literal["COMPLETE", "BELOW_SCOPE", "OUT_OF_RANGE", "INCOMPLETE"]
    signal_pin_map: Mapping[NonEmptyText, Reference] = Field(default_factory=dict)
    return_pin_map: Mapping[NonEmptyText, Reference] = Field(default_factory=dict)
    supply_pin_map: Mapping[NonEmptyText, Reference] = Field(default_factory=dict)
    shield_pin_map: Mapping[NonEmptyText, Reference] = Field(default_factory=dict)
    other_pin_map: Mapping[NonEmptyText, Reference] = Field(default_factory=dict)
    unclassified_pin_map: Mapping[NonEmptyText, Reference] = Field(default_factory=dict)
    signal_pin_count: NonNegativeCount
    return_pin_count: NonNegativeCount
    count_connected_returns_for_ratio: bool = Field(default=False, exclude_if=lambda v: not v)
    required_return_pin_count: NonNegativeCount
    connected_return_pins: tuple[Reference, ...] = ()
    allowed_return_nets: tuple[NetName, ...] = ()
    matching_return_pins: tuple[Reference, ...] = ()
    return_net_memberships: Mapping[NetName, tuple[Reference, ...]] = Field(default_factory=dict)
    required_return_pin_nets: Mapping[NonEmptyText, NetName] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    required_supply_pin_nets: Mapping[NonEmptyText, NetName] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    minimum_connected_supply_pins: NonNegativeCount | None = Field(
        default=None, exclude_if=lambda v: v is None
    )
    allowed_supply_nets: tuple[NetName, ...] = Field(default=(), exclude_if=lambda v: not v)
    require_common_supply_net: bool = Field(default=False, exclude_if=lambda v: not v)
    shared_supply_group: Identifier | None = Field(default=None, exclude_if=lambda v: v is None)
    require_shared_supply_net: bool = Field(default=False, exclude_if=lambda v: not v)
    expected_supply_connectors: tuple[Identifier, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )
    missing_supply_connectors: tuple[Identifier, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )
    shared_supply_nets: tuple[NetName, ...] = Field(default=(), exclude_if=lambda v: not v)
    supply_peer_connectors: tuple[Identifier, ...] = Field(default=(), exclude_if=lambda v: not v)
    minimum_supply_pins_by_net: Mapping[NetName, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    minimum_return_pins_by_net: Mapping[NetName, Annotated[int, Field(ge=1)]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    return_observed_nets: Mapping[NonEmptyText, tuple[NetName, ...]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    return_open_numbers: tuple[NonEmptyText, ...] = Field(default=(), exclude_if=lambda v: not v)
    supply_observed_nets: Mapping[NonEmptyText, tuple[NetName, ...]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    supply_open_numbers: tuple[NonEmptyText, ...] = Field(default=(), exclude_if=lambda v: not v)
    required_return_observed_nets: Mapping[NonEmptyText, tuple[NetName, ...]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    required_return_open_pins: tuple[NonEmptyText, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )
    return_pin_net_mismatches: tuple[str, ...] = Field(default=(), exclude_if=lambda v: not v)
    required_supply_observed_nets: Mapping[NonEmptyText, tuple[NetName, ...]] = Field(
        default_factory=dict, exclude_if=lambda v: not v
    )
    required_supply_open_pins: tuple[NonEmptyText, ...] = Field(
        default=(), exclude_if=lambda v: not v
    )
    supply_pin_net_mismatches: tuple[str, ...] = Field(default=(), exclude_if=lambda v: not v)
    require_common_return_net: bool = False
    require_shared_return_net: bool = False
    include_below_scope_in_shared_return: bool = Field(default=False, exclude_if=lambda v: not v)
    shared_return_group: Identifier | None = None
    expected_shared_connectors: tuple[Identifier, ...] = ()
    missing_shared_connectors: tuple[Identifier, ...] = ()
    shared_return_nets: tuple[NetName, ...] = ()
    return_peer_connectors: tuple[Identifier, ...] = ()
    minimum_connected_return_pins: NonNegativeCount | None = None
    signal_to_return_ratio: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None
    minimum_signal_pin_count: Annotated[int, Field(ge=1)]
    maximum_signal_to_return_ratio: ElectricalPositive
    basis: NonEmptyText
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def consistent_pin_inventory(self) -> ConnectorReturnDistributionEntry:
        validate_distribution_net_counts(self)
        if self.signal_pin_count != len(self.signal_pin_map) or self.return_pin_count != len(
            self.return_pin_map
        ):
            raise ValueError("Return-distribution counts must match the retained pin maps")
        maps = (
            self.signal_pin_map,
            self.return_pin_map,
            self.supply_pin_map,
            self.shield_pin_map,
            self.other_pin_map,
            self.unclassified_pin_map,
        )
        numbers = [number.casefold() for mapping in maps for number in mapping]
        pins = [pin.casefold() for mapping in maps for pin in mapping.values()]
        if len(set(numbers)) != len(numbers) or len(set(pins)) != len(pins):
            raise ValueError("Return-distribution role maps must be disjoint")
        if self.connector_reference is not None and any(
            pin.rpartition(".")[0].casefold() != self.connector_reference.casefold() for pin in pins
        ):
            raise ValueError("Return-distribution pins must belong to the connector")
        returns = {pin.casefold() for pin in self.return_pin_map.values()}
        connected = {pin.casefold() for pin in self.connected_return_pins}
        matching = {pin.casefold() for pin in self.matching_return_pins}
        members = [
            pin.casefold() for group in self.return_net_memberships.values() for pin in group
        ]
        if (
            len(connected) != len(self.connected_return_pins)
            or len(matching) != len(self.matching_return_pins)
            or not matching <= connected <= returns
            or len(set(members)) != len(members)
            or not set(members) <= connected
            or self.require_common_return_net
            and set(members) != connected
        ):
            raise ValueError("Return-distribution memberships must match connected return pins")
        if self.status != "INCOMPLETE" and self.required_supply_pin_nets:
            required = set(self.required_supply_pin_nets)
            if (
                not required <= self.supply_pin_map.keys()
                or required != set(self.required_supply_observed_nets)
                or not set(self.required_supply_open_pins) <= required
            ):
                raise ValueError(
                    "Required supply pin evidence must cover the exact mapped supply pins"
                )
            expected = required_contact_net_mismatches(
                self.required_supply_pin_nets,
                self.supply_pin_map,
                self.required_supply_observed_nets,
                frozenset(self.required_supply_open_pins),
            )
            if self.supply_pin_net_mismatches != expected:
                raise ValueError("Required supply pin mismatches must match observed net evidence")
        if self.status != "INCOMPLETE" and self.required_return_pin_nets:
            required = set(self.required_return_pin_nets)
            if (
                not required <= self.return_pin_map.keys()
                or required != set(self.required_return_observed_nets)
                or not set(self.required_return_open_pins) <= required
            ):
                raise ValueError(
                    "Required return pin evidence must cover the exact mapped return pins"
                )
            expected_mismatches = required_contact_net_mismatches(
                self.required_return_pin_nets,
                self.return_pin_map,
                self.required_return_observed_nets,
                frozenset(self.required_return_open_pins),
            )
            if self.return_pin_net_mismatches != expected_mismatches:
                raise ValueError("Required return pin mismatches must match observed net evidence")
            for number, nets in self.required_return_observed_nets.items():
                pin = self.return_pin_map[number]
                if (pin in self.connected_return_pins) != (
                    len(nets) == 1 and number not in self.required_return_open_pins
                ):
                    raise ValueError("Required return pin connectivity must match observed nets")
        if self.status != "INCOMPLETE":
            expected = (
                required_return_contacts(self.signal_pin_count, self.maximum_signal_to_return_ratio)
                if self.signal_pin_count >= self.minimum_signal_pin_count
                else 0
            )
            denominator = return_ratio_count(
                self.return_pin_count,
                len(self.connected_return_pins),
                self.count_connected_returns_for_ratio,
            )
            ratio = signal_to_return_ratio(self.signal_pin_count, denominator)
            if self.required_return_pin_count != expected or self.signal_to_return_ratio != ratio:
                raise ValueError("Return-distribution ratio must match retained contact counts")
            if (self.status == "BELOW_SCOPE") != (
                self.signal_pin_count < self.minimum_signal_pin_count
                and not self.return_pin_net_mismatches
                and not self.supply_pin_net_mismatches
                and not distribution_net_minimum_failed(self)
                and not (
                    self.include_below_scope_in_shared_return
                    and self.require_shared_return_net
                    and self.return_peer_connectors
                    and not self.shared_return_nets
                    and self.status == "OUT_OF_RANGE"
                )
                and not (
                    self.require_shared_supply_net
                    and self.supply_peer_connectors
                    and not self.shared_supply_nets
                    and self.status == "OUT_OF_RANGE"
                )
            ):
                raise ValueError("Return-distribution scope must match retained signal count")
            if self.status == "COMPLETE":
                if self.return_pin_net_mismatches or self.supply_pin_net_mismatches:
                    raise ValueError(
                        "Complete return distribution cannot contain pin-net mismatches"
                    )
                if denominator < expected:
                    raise ValueError("Complete return distribution must meet the contact ratio")
                if connected_return_minimum_failed(
                    self.minimum_connected_return_pins,
                    len(matching if self.allowed_return_nets else connected),
                    tuple(self.return_net_memberships.items()),
                    self.allowed_return_nets,
                    self.require_common_return_net,
                ):
                    raise ValueError("Complete return distribution must meet the connected minimum")
        return self

    @field_validator("return_net_memberships")
    @classmethod
    def freeze_net_memberships(
        cls, memberships: Mapping[NetName, tuple[Reference, ...]]
    ) -> Mapping[NetName, tuple[Reference, ...]]:
        return MappingProxyType(dict(memberships))

    @field_serializer("return_net_memberships")
    def serialize_net_memberships(
        self, memberships: Mapping[NetName, tuple[Reference, ...]]
    ) -> dict[NetName, tuple[Reference, ...]]:
        return dict(memberships)

    @field_validator("supply_observed_nets", "return_observed_nets")
    @classmethod
    def freeze_supply_observations(
        cls,
        observations: Mapping[NonEmptyText, tuple[NetName, ...]],
    ) -> Mapping[NonEmptyText, tuple[NetName, ...]]:
        return MappingProxyType(dict(observations))

    @field_validator("minimum_supply_pins_by_net", "minimum_return_pins_by_net")
    @classmethod
    def freeze_supply_minimums(cls, minimums: Mapping[str, int]) -> Mapping[str, int]:
        return MappingProxyType(dict(minimums))

    @field_serializer("minimum_supply_pins_by_net", "minimum_return_pins_by_net")
    def serialize_supply_minimums(self, minimums: Mapping[str, int]) -> dict[str, int]:
        return dict(minimums)

    @field_serializer("supply_observed_nets", "return_observed_nets")
    def serialize_supply_observations(
        self,
        observations: Mapping[NonEmptyText, tuple[NetName, ...]],
    ) -> dict[NonEmptyText, tuple[NetName, ...]]:
        return dict(observations)

    @field_validator(
        "signal_pin_map",
        "return_pin_map",
        "supply_pin_map",
        "shield_pin_map",
        "other_pin_map",
        "unclassified_pin_map",
    )
    @classmethod
    def freeze_pin_map(
        cls,
        pin_map: Mapping[NonEmptyText, Reference],
    ) -> Mapping[NonEmptyText, Reference]:
        """Copy and freeze each source pin assignment map."""
        return MappingProxyType(dict(pin_map))

    @field_serializer(
        "signal_pin_map",
        "return_pin_map",
        "supply_pin_map",
        "shield_pin_map",
        "other_pin_map",
        "unclassified_pin_map",
    )
    def serialize_pin_map(
        self,
        pin_map: Mapping[NonEmptyText, Reference],
    ) -> dict[NonEmptyText, Reference]:
        """Preserve ordinary mappings in Python and JSON model output."""
        return dict(pin_map)


class ConnectorReturnDistributionCoverageReport(StrictModel):
    """Source-bound review coverage for authored return-contact thresholds."""

    status: Literal["NOT_REQUESTED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = "NOT_REQUESTED"
    scope: NonEmptyText = (
        "Counts explicitly role-classified connector contacts for project-scoped signal/return "
        "ratios. It does not assert net equality, electrical capacity, or PCB continuity."
    )
    netlist_sha256: Digest | None = None
    interface_catalog_sha256: Digest | None = None
    entries: tuple[ConnectorReturnDistributionEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_configured(self) -> ConnectorReturnDistributionCoverageReport:
        if self.status in {"COMPLETE", "INCOMPLETE"} and (
            self.netlist_sha256 is None or self.interface_catalog_sha256 is None
        ):
            raise ValueError(
                "Configured return-distribution coverage must bind netlist and interface catalog"
            )
        if any(
            entry.status == "COMPLETE"
            and entry.require_shared_return_net
            and not entry.shared_return_nets
            for entry in self.entries
        ):
            raise ValueError("Complete return distribution requires shared return nets")
        if any(
            entry.status == "COMPLETE"
            and entry.require_shared_supply_net
            and not entry.shared_supply_nets
            for entry in self.entries
        ):
            raise ValueError("Complete supply distribution requires shared supply nets")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked return-distribution coverage must explain the evidence gap")
        return self

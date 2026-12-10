"""Typed contracts for exact project-authored relationships between schematic pins."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import Field, field_serializer, field_validator, model_validator

from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class PinRelationshipRule(StrictModel):
    id: Identifier
    basis: NonEmptyText
    topology: Literal["common_net", "separate_nets", "assigned", "unconnected"]
    pins: Annotated[tuple[Reference, ...], Field(min_length=1)]
    net: NetName | None = None

    @model_validator(mode="after")
    def valid_relationship(self) -> PinRelationshipRule:
        if len(set(self.pins)) != len(self.pins):
            raise ValueError("Pin relationship pins must be unique")
        if self.topology in {"common_net", "separate_nets"} and len(self.pins) < 2:
            raise ValueError("Connected pin relationships need at least two pins")
        if self.topology != "common_net" and self.net is not None:
            raise ValueError("Only common-net relationships can name one net")
        if self.net is not None and PurePosixPath(self.net).is_absolute():
            raise ValueError("Use the native net name without a leading slash")
        return self


class PinConnectivityAnalysis(StrictModel):
    mode: Literal["required"] = "required"
    basis: NonEmptyText
    scope: Literal["selected_pins", "all_reviewed_connector_pins"] = "selected_pins"
    rules: Annotated[tuple[PinRelationshipRule, ...], Field(min_length=1)]
    connector_pin_review_exceptions: Mapping[Reference, NonEmptyText] = Field(default_factory=dict)

    @field_validator("connector_pin_review_exceptions")
    @classmethod
    def freeze_connector_pin_review_exceptions(
        cls, value: Mapping[Reference, NonEmptyText]
    ) -> Mapping[Reference, NonEmptyText]:
        return MappingProxyType(dict(value))

    @field_serializer("connector_pin_review_exceptions", mode="plain")
    def serialize_connector_pin_review_exceptions(
        self, value: Mapping[Reference, NonEmptyText]
    ) -> dict[Reference, NonEmptyText]:
        return dict(value)

    @model_validator(mode="after")
    def distinct_rules(self) -> PinConnectivityAnalysis:
        identifiers = [rule.id for rule in self.rules]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Pin relationship IDs must be unique")
        for index, rule in enumerate(self.rules):
            for other in self.rules[index + 1 :]:
                conflict = _pin_relationship_conflict(rule, other)
                if conflict is not None:
                    raise ValueError(
                        f"Pin relationship rules {rule.id!r} and {other.id!r} conflict: {conflict}"
                    )
        exception_keys = tuple(pin.casefold() for pin in self.connector_pin_review_exceptions)
        if len(exception_keys) != len(set(exception_keys)):
            raise ValueError("Connector pin review exceptions must name unique pins")
        rule_pins = {pin.casefold() for rule in self.rules for pin in rule.pins}
        if rule_pins & set(exception_keys):
            raise ValueError(
                "A connector pin cannot have both a relationship rule and an exception"
            )
        if self.connector_pin_review_exceptions and self.scope != "all_reviewed_connector_pins":
            raise ValueError(
                "Connector pin review exceptions require all_reviewed_connector_pins scope"
            )
        return self


def _pin_relationship_conflict(left: PinRelationshipRule, right: PinRelationshipRule) -> str | None:
    """Return a reason when two authored rules cannot both hold."""
    overlap = {pin.casefold() for pin in left.pins} & {pin.casefold() for pin in right.pins}
    if not overlap:
        return None

    if "unconnected" in {left.topology, right.topology}:
        if left.topology != right.topology:
            return "an unconnected requirement overlaps a requirement for assigned nets"
        return None

    if left.topology == right.topology == "common_net":
        if left.net is not None and right.net is not None and left.net != right.net:
            return "overlapping common-net requirements specify different net names"
        return None

    topologies = {left.topology, right.topology}
    if topologies == {"common_net", "separate_nets"} and len(overlap) > 1:
        return "overlapping pins are required to share and separate from one another"
    return None

"""Typed report rows for generic component-peer pins left open."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .component_peer_pin_source_models import (
    ComponentPeerPinIdentitySource,
    peer_symbols_match_casefolded_identity,
)
from .component_peer_pin_types import (
    GENERIC_COMPONENT_MIXED_PIN_TYPES,
    GENERIC_COMPONENT_PEER_OPEN_RULE_IDS,
    GENERIC_COMPONENT_PIN_TYPES,
    ComponentPeerOpenRuleId,
)
from .connector_pin_metadata import pin_function_is_generic
from .model_primitives import NetName, NonEmptyText, Reference, StrictModel


class ComponentPeerOpenAssignmentSource(StrictModel):
    """One peer pin's exact zero-or-one net and original generic function text."""

    pin: Reference
    nets: tuple[NetName, ...]
    function: str | None

    @model_validator(mode="after")
    def assignment_is_unambiguous(self) -> ComponentPeerOpenAssignmentSource:
        if len(self.nets) > 1:
            raise ValueError("Generic component-peer open rows require unambiguous assignments")
        return self


class ComponentPeerOpenAnchorSource(StrictModel):
    """One exact pin and net assignment shared by every peer in the group."""

    pins: tuple[Reference, ...]
    net: NetName

    @model_validator(mode="after")
    def anchor_is_ordered_and_unique(self) -> ComponentPeerOpenAnchorSource:
        if len(self.pins) < 2 or len({pin.casefold() for pin in self.pins}) != len(self.pins):
            raise ValueError("Generic component-peer anchors require unique peer pins")
        if self.pins != tuple(sorted(self.pins, key=lambda pin: (pin.casefold(), pin))):
            raise ValueError("Generic component-peer anchor pins must be ordered")
        return self


class ComponentPeerOpenReportSource(StrictModel):
    """Native peer identities, pin metadata, assignments, and shared anchors."""

    rule_id: ComponentPeerOpenRuleId
    peer_identity_basis: Literal["exact_symbol", "part_id"]
    peer_identity: NonEmptyText
    peer_symbols: tuple[NonEmptyText, ...]
    components: tuple[ComponentPeerPinIdentitySource, ...]
    pin_number: NonEmptyText
    electrical_type: NonEmptyText
    assignments: tuple[ComponentPeerOpenAssignmentSource, ...]
    shared_anchors: tuple[ComponentPeerOpenAnchorSource, ...]

    @model_validator(mode="after")
    def source_rows_match_open_peer_candidate(self) -> ComponentPeerOpenReportSource:
        references = tuple(item.reference for item in self.components)
        if len(references) < 2 or len({item.casefold() for item in references}) != len(references):
            raise ValueError("Generic component-peer open rows require unique peer components")
        if references != tuple(sorted(references, key=str.casefold)):
            raise ValueError("Generic component-peer open components must be ordered")
        expected_pins = tuple(f"{reference}.{self.pin_number}" for reference in references)
        if tuple(item.pin for item in self.assignments) != expected_pins:
            raise ValueError("Generic component-peer assignments must cover exact peer pins")
        if len({item.pin.casefold() for item in self.assignments}) != len(self.assignments):
            raise ValueError("Generic component-peer assignment pins must be unique")

        symbols = tuple(
            sorted(
                {item.symbol for item in self.components},
                key=lambda item: (item.casefold(), item),
            )
        )
        if self.peer_symbols != symbols:
            raise ValueError("Generic component-peer symbols must match component identities")
        self._validate_peer_identity(symbols)
        self._validate_pin_policy()
        self._validate_shared_anchors(references)
        self._validate_assignment_pattern()
        return self

    def _validate_peer_identity(self, symbols: tuple[str, ...]) -> None:
        if self.peer_identity_basis == "exact_symbol":
            if not peer_symbols_match_casefolded_identity(self.peer_identity, symbols):
                raise ValueError("Exact-symbol peer identity must match every component")
            return
        if (
            len({item.casefold() for item in symbols}) < 2
            or any(
                item.part_id is None
                or item.part_id.strip().casefold() != self.peer_identity.casefold()
                for item in self.components
            )
            or len({item.value.strip().casefold() for item in self.components}) != 1
            or any(not item.value.strip() for item in self.components)
            or len({item.footprint.strip().casefold() for item in self.components}) != 1
            or any(not item.footprint.strip() for item in self.components)
        ):
            raise ValueError("PART_ID peers require matching complete component identities")

    def _validate_pin_policy(self) -> None:
        accepted_types = (
            GENERIC_COMPONENT_PIN_TYPES
            if self.rule_id == "component.generic_peer_pin_all_open"
            else GENERIC_COMPONENT_MIXED_PIN_TYPES
        )
        if self.electrical_type.casefold() not in accepted_types:
            raise ValueError("Generic component-peer source has an unsupported electrical type")
        functions = tuple(item.function for item in self.assignments)
        if (
            len({function.casefold() if function is not None else None for function in functions})
            > 1
        ):
            raise ValueError("Generic component-peer functions must match across peers")
        if any(not pin_function_is_generic(function) for function in functions):
            raise ValueError("Generic component-peer source requires generic pin functions")

    def _validate_shared_anchors(self, references: tuple[str, ...]) -> None:
        if not self.shared_anchors:
            raise ValueError("Generic component-peer open rows require a shared anchor")
        target_number = self.pin_number.casefold()
        for anchor in self.shared_anchors:
            anchor_references = tuple(pin.rpartition(".")[0] for pin in anchor.pins)
            anchor_numbers = tuple(pin.rpartition(".")[2] for pin in anchor.pins)
            if anchor_references != references or len({n.casefold() for n in anchor_numbers}) != 1:
                raise ValueError("Generic component-peer anchors must cover exact peer components")
            if anchor_numbers[0].casefold() == target_number:
                raise ValueError("Generic component-peer anchors must use a different pin")

    def _validate_assignment_pattern(self) -> None:
        open_rows = tuple(item for item in self.assignments if not item.nets)
        assigned_rows = tuple(item for item in self.assignments if item.nets)
        if self.rule_id == "component.generic_peer_pin_all_open":
            if len(open_rows) != len(self.assignments):
                raise ValueError("All-open component peers require every target pin open")
            return
        assigned_nets = {item.nets[0] for item in assigned_rows}
        if (
            len(self.assignments) < 3
            or not open_rows
            or len(assigned_rows) < 2
            or len(assigned_nets) != 1
        ):
            raise ValueError("Mixed-open component peers require two assignments on one exact net")

    @property
    def shared_anchor_contacts(self) -> tuple[str, ...]:
        """Render the established evidence labels from the structured anchor facts."""
        return tuple(" / ".join(item.pins) + f" -> {item.net}" for item in self.shared_anchors)


ComponentPeerOpenReportSourceRows = tuple[ComponentPeerOpenReportSource, ...] | None


def validate_source_rows(
    rule_id: str, sources: tuple[ComponentPeerOpenReportSource, ...], count: int
) -> None:
    """Keep optional source rows attached to their rule and exact finding count."""
    if rule_id not in GENERIC_COMPONENT_PEER_OPEN_RULE_IDS:
        raise ValueError("Generic component-peer open sources belong to all-open rules")
    if len(sources) != count:
        raise ValueError("Generic component-peer open source rows must match finding counts")
    if any(item.rule_id != rule_id for item in sources):
        raise ValueError("Generic component-peer open sources must match their coverage rule")


def validate_optional_coverage_source_rows(
    rule_id: str,
    sources: ComponentPeerOpenReportSourceRows,
    count: int,
) -> None:
    """Validate optional source rows when a component coverage row carries them."""
    if sources is not None:
        validate_source_rows(rule_id, sources, count)

"""Typed source rows for named component power-input peer findings."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .component_peer_pin_source_models import (
    ComponentPeerPinIdentitySource,
    peer_symbols_match_casefolded_identity,
)
from .model_primitives import NetName, NonEmptyText, Reference, StrictModel

NamedPowerInputRuleId = Literal[
    "component.peer_power_input_named_assignment_divergence",
    "component.peer_power_input_open_assignment",
    "component.peer_power_input_named_all_open",
]
NAMED_POWER_INPUT_RULE_IDS: frozenset[NamedPowerInputRuleId] = frozenset(
    {
        "component.peer_power_input_named_assignment_divergence",
        "component.peer_power_input_open_assignment",
        "component.peer_power_input_named_all_open",
    }
)


def validate_named_power_input_source_rows(
    rule_id: NamedPowerInputRuleId,
    sources: tuple[NamedPowerInputPeerSource, ...],
    finding_count: int,
) -> None:
    """Validate a coverage row's named-power source projection."""
    if len(sources) != finding_count:
        raise ValueError("Named power-input source rows must match finding counts")
    if any(item.rule_id != rule_id for item in sources):
        raise ValueError("Named power-input sources must match their coverage rule")


class NamedPowerInputAssignmentSource(StrictModel):
    """One matching peer pin's exact net and native function observations."""

    pin: Reference
    nets: tuple[NetName, ...]
    function: NonEmptyText

    @model_validator(mode="after")
    def assignment_is_unambiguous(self) -> NamedPowerInputAssignmentSource:
        if len(self.nets) > 1:
            raise ValueError("Named power-input sources require unambiguous assignments")
        return self


class NamedPowerInputPeerSource(StrictModel):
    """Exact identities, functions, and assignments for one named peer finding."""

    rule_id: NamedPowerInputRuleId
    peer_identity_basis: Literal["exact_symbol", "part_id"]
    peer_identity: NonEmptyText
    peer_symbols: tuple[NonEmptyText, ...]
    components: tuple[ComponentPeerPinIdentitySource, ...]
    electrical_type: Literal["power_in"]
    pin_number: NonEmptyText
    assignments: tuple[NamedPowerInputAssignmentSource, ...]

    @model_validator(mode="after")
    def source_rows_match_named_peer_candidate(self) -> NamedPowerInputPeerSource:
        references = tuple(item.reference for item in self.components)
        if len(references) < 2 or len({item.casefold() for item in references}) != len(references):
            raise ValueError("Named power-input sources require unique peer components")
        if references != tuple(sorted(references, key=str.casefold)):
            raise ValueError("Named power-input components must be ordered")
        expected_pins = tuple(f"{reference}.{self.pin_number}" for reference in references)
        if tuple(item.pin for item in self.assignments) != expected_pins:
            raise ValueError("Named power-input assignments must cover exact peer pins")
        if len({item.pin.casefold() for item in self.assignments}) != len(self.assignments):
            raise ValueError("Named power-input assignment pins must be unique")
        functions = {item.function.casefold() for item in self.assignments}
        if len(functions) != 1:
            raise ValueError("Named power-input sources require one matching native function")

        symbols = tuple(
            sorted(
                {item.symbol for item in self.components}, key=lambda item: (item.casefold(), item)
            )
        )
        if self.peer_symbols != symbols:
            raise ValueError("Named power-input symbols must match component identities")
        if self.peer_identity_basis == "exact_symbol":
            if not peer_symbols_match_casefolded_identity(self.peer_identity, symbols):
                raise ValueError("Exact-symbol power-input identity must match every peer")
        elif (
            len(symbols) < 2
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
            raise ValueError("PART_ID power-input peers require matching complete identities")

        open_count = sum(not item.nets for item in self.assignments)
        assigned_nets = {item.nets[0] for item in self.assignments if item.nets}
        match self.rule_id:
            case "component.peer_power_input_named_assignment_divergence":
                if open_count or len(assigned_nets) < 2:
                    raise ValueError(
                        "Named power-input divergence requires different assigned nets"
                    )
            case "component.peer_power_input_open_assignment":
                if open_count == 0 or open_count == len(self.assignments):
                    raise ValueError("Named power-input open assignment requires mixed peers")
            case "component.peer_power_input_named_all_open":
                if open_count != len(self.assignments):
                    raise ValueError("Named all-open power-input sources require every peer open")
        return self

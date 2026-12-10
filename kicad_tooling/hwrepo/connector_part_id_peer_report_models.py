"""Typed source rows for saved connector PART_ID peer coverage."""

from __future__ import annotations

from pydantic import model_validator

from .model_primitives import Identifier, NonEmptyText, Reference, StrictModel


class ConnectorPartIdPeerPinCandidatePinSource(StrictModel):
    """Native function, electrical type, and assignment for one declared pin."""

    number: NonEmptyText
    function: str | None = None
    electrical_type: str | None = None
    assignments: tuple[str, ...] = ()


class ConnectorPartIdPeerPinCandidateMemberSource(StrictModel):
    """Identity and complete pin evidence for one fitted PART_ID peer."""

    reference: Reference
    part_id: Identifier
    value: NonEmptyText
    footprint: str
    symbol: NonEmptyText
    pin_numbers: tuple[NonEmptyText, ...]
    observed_pin_numbers: tuple[NonEmptyText, ...] = ()
    pins: tuple[ConnectorPartIdPeerPinCandidatePinSource, ...]
    peer_assignment_group: NonEmptyText | None = None
    peer_assignment_basis: NonEmptyText | None = None

    @model_validator(mode="after")
    def candidate_pin_sources_match_inventory(
        self,
    ) -> ConnectorPartIdPeerPinCandidateMemberSource:
        if tuple(pin.number for pin in self.pins) != self.pin_numbers:
            raise ValueError("PART_ID peer pin sources must preserve the native inventory")
        if (self.peer_assignment_group is None) != (self.peer_assignment_basis is None):
            raise ValueError("Reviewed PART_ID peer scopes require both group and basis")
        return self


class ConnectorPartIdPeerPinCandidateSource(StrictModel):
    """All source facts selected for one cross-symbol PART_ID comparison."""

    part_id: Identifier
    members: tuple[ConnectorPartIdPeerPinCandidateMemberSource, ...]

    @model_validator(mode="after")
    def members_share_part_identity(self) -> ConnectorPartIdPeerPinCandidateSource:
        if len(self.members) < 2:
            raise ValueError("PART_ID peer source rows require at least two members")
        if len({member.reference.casefold() for member in self.members}) != len(self.members):
            raise ValueError("PART_ID peer source references must be unique")
        if len({member.symbol.casefold() for member in self.members}) < 2:
            raise ValueError("PART_ID peer source rows require cross-symbol peers")
        if any(member.part_id.casefold() != self.part_id.casefold() for member in self.members):
            raise ValueError("PART_ID peer source members must share the selected identity")
        return self

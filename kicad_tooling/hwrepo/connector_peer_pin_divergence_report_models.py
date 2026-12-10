"""Typed report source rows for generic connector peer assignment divergence."""

from __future__ import annotations

from collections import Counter
from typing import Annotated

from pydantic import Field, model_validator

from .connector_peer_pin_assignment_outlier_source_models import (
    ConnectorPeerPinAssignmentEvidenceRow,
)
from .connector_peer_pin_report_source_primitives import ConnectorPeerPinIdentityBasis
from .model_primitives import Identifier, NonEmptyText, Reference, StrictModel


class ConnectorPeerPinAssignmentDivergenceCandidateSource(StrictModel):
    """The exact assigned peer contacts and review scope for one divergence finding."""

    symbol: NonEmptyText
    pin_number: NonEmptyText
    assignments: Annotated[tuple[ConnectorPeerPinAssignmentEvidenceRow, ...], Field(min_length=2)]
    missing_function_pins: Annotated[tuple[Reference, ...], Field(min_length=1)]
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()
    peer_identity_basis: ConnectorPeerPinIdentityBasis
    peer_identity: str = ""
    peer_symbols: tuple[NonEmptyText, ...] = ()
    common_anchor_pin_numbers: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def source_rows_match_one_divergence(
        self,
    ) -> ConnectorPeerPinAssignmentDivergenceCandidateSource:
        pins = tuple(item.pin for item in self.assignments)
        pin_keys = tuple(pin.casefold() for pin in pins)
        if len(set(pin_keys)) != len(pin_keys):
            raise ValueError("Connector divergence assignment rows must be unique")
        if any(pin.rpartition(".")[2].casefold() != self.pin_number.casefold() for pin in pins):
            raise ValueError("Connector divergence assignment rows must share one pin number")
        references = tuple(pin.rpartition(".")[0].casefold() for pin in pins)
        if not all(references) or len(set(references)) != len(references):
            raise ValueError("Connector divergence rows must contain one pin per peer")
        if any(not row.assignments for row in self.assignments):
            raise ValueError("Connector divergence rows must retain fully assigned contacts")
        signatures = tuple(row.assignments for row in self.assignments)
        if len(set(signatures)) < 2:
            raise ValueError("Connector divergence rows must retain different assignments")
        counts = Counter(signatures)
        highest_count = max(counts.values())
        if highest_count >= 2 and sum(value == highest_count for value in counts.values()) == 1:
            raise ValueError("Connector divergence rows cannot have a unique majority assignment")

        missing_keys = tuple(pin.casefold() for pin in self.missing_function_pins)
        if len(set(missing_keys)) != len(missing_keys) or not set(missing_keys) <= set(pin_keys):
            raise ValueError("Connector divergence missing-function pins must be assignment rows")
        if len(pins) - len(missing_keys) >= 2:
            raise ValueError("Connector divergence rows need fewer than two meaningful functions")

        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped connector divergence requires its reviewed comparison basis")
        if len(set(self.peer_assignment_basis)) != len(self.peer_assignment_basis):
            raise ValueError("Connector divergence comparison basis entries must be unique")

        if self.peer_identity_basis == "exact_symbol":
            if self.peer_identity or self.peer_symbols or self.common_anchor_pin_numbers:
                raise ValueError("Exact-symbol divergence cannot carry PART_ID identity or anchors")
        else:
            peer_symbols = tuple(
                sorted(set(self.peer_symbols), key=lambda item: (item.casefold(), item))
            )
            if (
                not self.peer_identity
                or len(peer_symbols) < 2
                or self.peer_symbols != peer_symbols
                or self.symbol != "multiple connector symbols"
            ):
                raise ValueError("PART_ID divergence needs its reviewed peer identity")

        anchors = tuple(item.casefold() for item in self.common_anchor_pin_numbers)
        if len(set(anchors)) != len(anchors) or any(
            anchor == self.pin_number.casefold() for anchor in anchors
        ):
            raise ValueError("Connector divergence anchors must be unique non-target pins")
        if self.common_anchor_pin_numbers != tuple(
            sorted(self.common_anchor_pin_numbers, key=lambda item: (item.casefold(), item))
        ):
            raise ValueError("Connector divergence anchors must be ordered")
        return self

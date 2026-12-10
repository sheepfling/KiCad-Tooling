"""Typed source rows for connector peer assignment divergence and outliers."""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, model_validator

from .connector_peer_pin_report_source_primitives import ConnectorPeerPinIdentityBasis
from .model_primitives import Identifier, NetName, NonEmptyText, Reference, StrictModel


class ConnectorPeerPinAssignmentEvidenceRow(StrictModel):
    """One native connector pin and the exact nets assigned to it."""

    pin: Reference
    assignments: tuple[NetName, ...]


class ConnectorPeerPinAssignmentOutlierCandidateSource(StrictModel):
    """Typed source projection for one generic connector assignment outlier."""

    symbol: NonEmptyText
    pin_number: NonEmptyText
    assignments: Annotated[tuple[ConnectorPeerPinAssignmentEvidenceRow, ...], Field(min_length=2)]
    outlier_pins: Annotated[tuple[Reference, ...], Field(min_length=1)]
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()
    peer_identity_basis: ConnectorPeerPinIdentityBasis
    peer_identity: str = ""
    peer_symbols: tuple[NonEmptyText, ...] = ()
    common_anchor_pin_numbers: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def source_rows_match_one_outlier(self) -> ConnectorPeerPinAssignmentOutlierCandidateSource:
        pins = tuple(item.pin for item in self.assignments)
        ordered_pins = tuple(sorted(pins, key=lambda item: (item.casefold(), item)))
        if pins != ordered_pins or len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Connector outlier assignment rows must be unique and ordered")
        if any(pin.rpartition(".")[2].casefold() != self.pin_number.casefold() for pin in pins):
            raise ValueError("Connector outlier assignment rows must share one pin number")
        references = tuple(pin.rpartition(".")[0].casefold() for pin in pins)
        if not all(references) or len(set(references)) != len(references):
            raise ValueError("Connector outlier rows must contain one pin per peer")
        outlier_keys = tuple(pin.casefold() for pin in self.outlier_pins)
        if (
            len(outlier_keys) != len(set(outlier_keys))
            or not set(outlier_keys) <= {pin.casefold() for pin in pins}
            or self.outlier_pins
            != tuple(sorted(self.outlier_pins, key=lambda item: (item.casefold(), item)))
        ):
            raise ValueError("Connector outlier pins must be unique ordered assignment rows")
        if self.peer_identity_basis == "exact_symbol":
            if self.peer_identity or self.peer_symbols:
                raise ValueError("Exact-symbol outliers cannot carry PART_ID peer identity")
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
                raise ValueError("PART_ID outlier sources need their reviewed peer identity")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped connector outliers require their review basis")
        if self.common_anchor_pin_numbers != tuple(
            sorted(self.common_anchor_pin_numbers, key=lambda item: (item.casefold(), item))
        ):
            raise ValueError("Connector outlier anchor pin numbers must be ordered")
        return self

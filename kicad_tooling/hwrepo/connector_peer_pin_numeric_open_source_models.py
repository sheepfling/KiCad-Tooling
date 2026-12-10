"""Typed source rows for numeric-only connector peer-open findings."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from typing import Annotated

from pydantic import Field, model_validator

from .connector_peer_pin_report_source_primitives import (
    ConnectorGenericPeerPinElectricalType,
    ConnectorPeerPinIdentityBasis,
)
from .model_primitives import Digest, Identifier, NetName, NonEmptyText, Reference, StrictModel


class ConnectorNumericPeerOpenPinSource(StrictModel):
    """One assigned or open connector contact with its native identity and metadata."""

    pin: Reference
    assignments: tuple[NetName, ...]
    function: NonEmptyText
    electrical_type: ConnectorGenericPeerPinElectricalType
    component_symbol: NonEmptyText
    part_id: NonEmptyText | None
    component_value: NonEmptyText
    footprint: NonEmptyText


class ConnectorNumericPeerOpenAnchorSource(StrictModel):
    """One other connector contact that anchors the peer comparison to an exact net."""

    pin_number: NonEmptyText
    pins: Annotated[tuple[Reference, ...], Field(min_length=2)]
    net: NetName

    @property
    def display(self) -> str:
        return " / ".join(self.pins) + f" -> {self.net}"


class ConnectorNumericPeerOpenNoConnectMarkerSource(StrictModel):
    """Source-bound schematic no-connect marker attached to an open peer contact."""

    pin: Reference
    marker_uuid: NonEmptyText
    source_path: NonEmptyText
    source_sha256: Digest
    sheet_instance_path: NonEmptyText
    point_mm: tuple[float, float]

    @model_validator(mode="after")
    def marker_is_project_local_and_finite(self) -> ConnectorNumericPeerOpenNoConnectMarkerSource:
        if self.source_path.startswith("/") or "\\" in self.source_path:
            raise ValueError("No-connect source paths must be project-relative")
        if ".." in self.source_path.split("/"):
            raise ValueError("No-connect source paths cannot escape the project")
        if not self.sheet_instance_path.startswith("/"):
            raise ValueError("No-connect evidence must retain its sheet-instance path")
        if len(self.point_mm) != 2 or not all(math.isfinite(value) for value in self.point_mm):
            raise ValueError("No-connect evidence must retain finite schematic coordinates")
        if re.fullmatch(r"[0-9a-f]{64}", self.source_sha256) is None:
            raise ValueError("No-connect evidence must retain a SHA-256 source digest")
        return self


class ConnectorNumericPeerOpenCandidateSource(StrictModel):
    """Typed source projection for one numeric-only connector open outlier."""

    symbol: NonEmptyText
    pin_number: NonEmptyText
    electrical_type: ConnectorGenericPeerPinElectricalType
    assignment_rows: Annotated[tuple[ConnectorNumericPeerOpenPinSource, ...], Field(min_length=2)]
    shared_anchors: Annotated[tuple[ConnectorNumericPeerOpenAnchorSource, ...], Field(min_length=1)]
    peer_assignment_group: Identifier | None = None
    peer_assignment_basis: tuple[NonEmptyText, ...] = ()
    peer_identity_basis: ConnectorPeerPinIdentityBasis
    peer_identity: str = ""
    peer_symbols: tuple[NonEmptyText, ...] = ()
    schematic_no_connect_markers: tuple[ConnectorNumericPeerOpenNoConnectMarkerSource, ...] = ()

    @property
    def assignments(self) -> Mapping[Reference, tuple[NetName, ...]]:
        return {item.pin: item.assignments for item in self.assignment_rows}

    @property
    def pin_metadata(self) -> Mapping[Reference, ConnectorNumericPeerOpenPinSource]:
        return {item.pin: item for item in self.assignment_rows}

    @model_validator(mode="after")
    def source_rows_match_one_open_outlier(self) -> ConnectorNumericPeerOpenCandidateSource:
        pins = tuple(item.pin for item in self.assignment_rows)
        if pins != tuple(sorted(pins, key=lambda item: (item.casefold(), item))):
            raise ValueError("Numeric peer-open assignment rows must be ordered")
        if len({pin.casefold() for pin in pins}) != len(pins):
            raise ValueError("Numeric peer-open assignment rows must be unique")
        references = tuple(pin.rpartition(".")[0] for pin in pins)
        reference_keys = tuple(reference.casefold() for reference in references)
        if not all(reference_keys) or len(set(reference_keys)) != len(reference_keys):
            raise ValueError("Numeric peer-open rows must contain one pin per connector peer")
        if any(pin.rpartition(".")[2].casefold() != self.pin_number.casefold() for pin in pins):
            raise ValueError("Numeric peer-open rows must share one connector pin number")
        if not any(not item.assignments for item in self.assignment_rows) or not any(
            item.assignments for item in self.assignment_rows
        ):
            raise ValueError("Numeric peer-open rows need both assigned and open contacts")
        assigned = {item.assignments for item in self.assignment_rows if item.assignments}
        if len(assigned) != 1 or any(len(item.assignments) > 1 for item in self.assignment_rows):
            raise ValueError("Numeric peer-open peers must have one unambiguous assigned net")
        if any(
            len(item.assignments) != len({net.casefold() for net in item.assignments})
            for item in self.assignment_rows
        ):
            raise ValueError("Numeric peer-open assignment rows cannot repeat a net")
        for item in self.assignment_rows:
            if re.fullmatch(r"[0-9]+", item.function) is None:
                raise ValueError("Numeric peer-open rows must retain generic numeric functions")
            if item.electrical_type != self.electrical_type:
                raise ValueError("Numeric peer-open rows must share one electrical type")

        if self.peer_identity_basis == "exact_symbol":
            if (
                self.peer_identity
                or self.peer_symbols
                or any(
                    item.component_symbol.casefold() != self.symbol.casefold()
                    for item in self.assignment_rows
                )
            ):
                raise ValueError("Exact-symbol peer-open rows must match their native symbol")
        else:
            peer_symbols = tuple(
                sorted(
                    {item.component_symbol for item in self.assignment_rows},
                    key=lambda item: (item.casefold(), item),
                )
            )
            if (
                not self.peer_identity
                or self.symbol != "multiple connector symbols"
                or len(peer_symbols) < 2
                or self.peer_symbols != peer_symbols
                or any(
                    item.part_id is None or item.part_id.casefold() != self.peer_identity.casefold()
                    for item in self.assignment_rows
                )
                or len({(item.component_value, item.footprint) for item in self.assignment_rows})
                != 1
            ):
                raise ValueError("PART_ID peer-open rows must retain one exact native identity")
        if (self.peer_assignment_group is None) != (not self.peer_assignment_basis):
            raise ValueError("Scoped numeric peer-open rows require their review basis")

        anchor_displays = tuple(item.display for item in self.shared_anchors)
        if anchor_displays != tuple(
            sorted(anchor_displays, key=lambda item: (item.casefold(), item))
        ):
            raise ValueError("Numeric peer-open anchors must be ordered deterministically")
        for anchor in self.shared_anchors:
            anchor_keys = tuple(pin.rpartition(".")[0].casefold() for pin in anchor.pins)
            anchor_numbers = {pin.rpartition(".")[2].casefold() for pin in anchor.pins}
            if (
                anchor_keys != reference_keys
                or len(anchor_numbers) != 1
                or next(iter(anchor_numbers)) != anchor.pin_number.casefold()
                or anchor.pin_number.casefold() == self.pin_number.casefold()
            ):
                raise ValueError("Numeric peer-open anchors must cover the peers on another pin")

        open_pin_keys = {
            item.pin.casefold() for item in self.assignment_rows if not item.assignments
        }
        marker_order = tuple(
            sorted(
                self.schematic_no_connect_markers,
                key=lambda item: (
                    item.pin.casefold(),
                    item.pin,
                    item.source_path,
                    item.sheet_instance_path,
                    item.marker_uuid,
                ),
            )
        )
        marker_ids = tuple(
            (item.source_path, item.sheet_instance_path, item.marker_uuid)
            for item in self.schematic_no_connect_markers
        )
        if self.schematic_no_connect_markers != marker_order or len(marker_ids) != len(
            set(marker_ids)
        ):
            raise ValueError("No-connect marker rows must be unique and ordered")
        if any(
            item.pin.casefold() not in open_pin_keys for item in self.schematic_no_connect_markers
        ):
            raise ValueError("No-connect markers must match an open native peer pin")
        return self

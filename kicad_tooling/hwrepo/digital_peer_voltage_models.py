"""Typed coverage model for digital peer-voltage analysis."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    Reference,
    RepositoryPath,
    StrictModel,
)
from .serial_logic_models import SerialLogicInputLimits, SerialLogicOutputLimits


class DigitalPeerVoltageRailEvidence(StrictModel):
    """Parsed label clue retained for one report-bound peer finding."""

    net: NetName
    label_value: NonEmptyText

    @model_validator(mode="after")
    def label_value_is_canonical_voltage(self) -> DigitalPeerVoltageRailEvidence:
        _parse_voltage_label(self.label_value)
        return self


class DigitalPeerVoltageLinkEvidence(StrictModel):
    """Exact output-to-input native pin assignments for one reviewed link."""

    net: NetName
    output_pin: Reference
    output_function: NonEmptyText
    output_type: NonEmptyText
    input_pin: Reference
    input_function: NonEmptyText
    input_type: NonEmptyText


class DigitalPeerVoltageReviewEvidence(StrictModel):
    """Source projection for one grouped SPI or serial voltage review."""

    interface: Literal["SPI", "serial"]
    output_reference: Identifier
    input_reference: Identifier
    output_rail: DigitalPeerVoltageRailEvidence
    input_rail: DigitalPeerVoltageRailEvidence
    links: Annotated[tuple[DigitalPeerVoltageLinkEvidence, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def review_links_match_endpoints(self) -> DigitalPeerVoltageReviewEvidence:
        if self.output_reference.casefold() == self.input_reference.casefold():
            raise ValueError("Digital-peer voltage endpoints must be distinct components")
        if _parse_voltage_label(self.output_rail.label_value) == _parse_voltage_label(
            self.input_rail.label_value
        ):
            raise ValueError("Digital-peer voltage review requires different label values")
        link_keys = tuple(
            (item.net.casefold(), item.output_pin.casefold(), item.input_pin.casefold())
            for item in self.links
        )
        if len(set(link_keys)) != len(link_keys):
            raise ValueError("Digital-peer voltage review links must be unique")
        if any(
            item.output_pin.rsplit(".", 1)[0].casefold() != self.output_reference.casefold()
            or item.input_pin.rsplit(".", 1)[0].casefold() != self.input_reference.casefold()
            for item in self.links
        ):
            raise ValueError("Digital-peer voltage links must match their reviewed endpoints")
        return self


class DigitalPeerVoltageScopeEvidence(StrictModel):
    """Authored voltage-map state and exact source identity for one finding."""

    state: Literal["not_configured", "pending", "not_applicable", "required"]
    source_path: RepositoryPath | None = None
    source_sha256: Digest | None = None

    @model_validator(mode="after")
    def source_identity_is_paired(self) -> DigitalPeerVoltageScopeEvidence:
        if (self.source_path is None) != (self.source_sha256 is None):
            raise ValueError("Digital-peer voltage source path and hash must be recorded together")
        return self


class DigitalPeerVoltageFindingEvidence(StrictModel):
    """Typed native and authored evidence retained for one report candidate."""

    peer: DigitalPeerVoltageReviewEvidence
    scope: DigitalPeerVoltageScopeEvidence


class DigitalPeerVoltageRuleCoverage(StrictModel):
    """Applicability counts for one named-function direct-peer voltage heuristic."""

    rule_id: Literal["bus.spi_peer_voltage_review", "bus.serial_peer_voltage_review"]
    status: Literal["NO_SUPPORTED_ENDPOINTS", "NO_DIRECT_PEERS", "INCOMPLETE", "EVALUATED"]
    mode: Literal["review", "block", "off"]
    netlist_sha256: Digest
    authored_map_state: Literal["not_configured", "pending", "not_applicable", "required"]
    authored_map_path: RepositoryPath | None = None
    authored_map_sha256: Digest | None = None
    recognized_endpoint_count: NonNegativeCount = 0
    assigned_endpoint_count: NonNegativeCount = 0
    direct_peer_link_count: NonNegativeCount = 0
    voltage_comparison_count: NonNegativeCount = 0
    same_voltage_link_count: NonNegativeCount = 0
    different_voltage_link_count: NonNegativeCount = 0
    mapped_mismatch_link_count: NonNegativeCount = 0
    candidate_group_count: NonNegativeCount = 0
    # None preserves the schema-v1-v16 count-only representation.
    candidate_sources: tuple[DigitalPeerVoltageFindingEvidence, ...] | None = None

    @model_validator(mode="after")
    def counts_match_scope(self) -> DigitalPeerVoltageRuleCoverage:
        if (self.authored_map_path is None) != (self.authored_map_sha256 is None):
            raise ValueError("Digital-peer voltage map path and hash must be recorded together")
        if self.assigned_endpoint_count > self.recognized_endpoint_count:
            raise ValueError("Assigned digital-peer endpoints cannot exceed recognized endpoints")
        if self.direct_peer_link_count < self.voltage_comparison_count:
            raise ValueError("Voltage comparisons cannot exceed direct peer links")
        if self.voltage_comparison_count != (
            self.same_voltage_link_count + self.different_voltage_link_count
        ):
            raise ValueError("Digital-peer voltage comparison counts do not balance")
        if self.mapped_mismatch_link_count > self.different_voltage_link_count:
            raise ValueError("Mapped voltage mismatches cannot exceed different-voltage links")
        if self.candidate_group_count > (
            self.different_voltage_link_count - self.mapped_mismatch_link_count
        ):
            raise ValueError("Candidate groups must be supported by uncovered mismatched links")
        if self.candidate_sources is not None:
            if len(self.candidate_sources) != self.candidate_group_count:
                raise ValueError("Digital-peer voltage candidate sources must match their count")
            interface = "SPI" if self.rule_id == "bus.spi_peer_voltage_review" else "serial"
            source_keys = tuple(
                (
                    item.peer.output_reference.casefold(),
                    item.peer.input_reference.casefold(),
                    item.peer.output_rail.net.casefold(),
                    item.peer.output_rail.label_value,
                    item.peer.input_rail.net.casefold(),
                    item.peer.input_rail.label_value,
                )
                for item in self.candidate_sources
            )
            if len(set(source_keys)) != len(source_keys):
                raise ValueError("Digital-peer voltage candidate sources must be unique")
            if any(
                item.peer.interface != interface
                or item.scope.state != self.authored_map_state
                or item.scope.source_path != self.authored_map_path
                or item.scope.source_sha256 != self.authored_map_sha256
                for item in self.candidate_sources
            ):
                raise ValueError("Digital-peer voltage sources must match their coverage scope")

        expected_status = (
            "NO_SUPPORTED_ENDPOINTS"
            if self.recognized_endpoint_count == 0
            else "INCOMPLETE"
            if self.assigned_endpoint_count < self.recognized_endpoint_count
            or self.voltage_comparison_count < self.direct_peer_link_count
            else "NO_DIRECT_PEERS"
            if self.direct_peer_link_count == 0
            else "EVALUATED"
        )
        if self.status != expected_status:
            raise ValueError("Digital-peer voltage coverage status does not match its counts")
        return self


def _parse_voltage_label(value: str) -> Decimal:
    """Parse the canonical display label retained by the voltage candidate."""
    if not value.endswith(" V"):
        raise ValueError("Digital-peer voltage label values must use the canonical V suffix")
    try:
        voltage = Decimal(value[:-2])
    except InvalidOperation as exc:
        raise ValueError("Digital-peer voltage label values must be decimal numbers") from exc
    if not voltage.is_finite() or f"{format(voltage.normalize(), 'f')} V" != value:
        raise ValueError("Digital-peer voltage label values must be finite and canonical")
    return voltage


class DigitalLogicOutputLimits(SerialLogicOutputLimits):
    """Guaranteed output ranges for a mapped direct digital peer."""


class DigitalLogicInputLimits(SerialLogicInputLimits):
    """Receiver thresholds and absolute limits for a mapped digital peer."""


class DigitalPeerPinRequirement(StrictModel):
    """Exact, source-bound identity and net assignment for one peer pin."""

    reference: Identifier
    symbol: NonEmptyText
    footprint: NonEmptyText
    pin: Reference
    net: NetName

    @model_validator(mode="after")
    def pin_belongs_to_component(self) -> DigitalPeerPinRequirement:
        if (
            "." not in self.pin
            or self.pin.rsplit(".", 1)[0].casefold() != self.reference.casefold()
        ):
            raise ValueError("Digital peer pin must be qualified by its declared component")
        return self


class DigitalPeerVoltageLink(StrictModel):
    """One reviewed, directly connected output-to-input relationship."""

    id: Identifier
    basis: NonEmptyText
    driver: DigitalPeerPinRequirement
    receiver: DigitalPeerPinRequirement
    output_limits: DigitalLogicOutputLimits | None = None
    input_limits: DigitalLogicInputLimits | None = None

    @model_validator(mode="after")
    def direct_peer_pin_map(self) -> DigitalPeerVoltageLink:
        if self.driver.reference.casefold() == self.receiver.reference.casefold():
            raise ValueError("Digital peer endpoints must be distinct components")
        if self.driver.pin.casefold() == self.receiver.pin.casefold():
            raise ValueError("Digital peer endpoints must use distinct pins")
        if self.driver.net != self.receiver.net:
            raise ValueError("Direct digital peer endpoints must declare the same net")
        return self


class DigitalPeerVoltageAnalysis(StrictModel):
    mode: Literal["required"] = "required"
    basis: NonEmptyText
    links: Annotated[tuple[DigitalPeerVoltageLink, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_link_ids(self) -> DigitalPeerVoltageAnalysis:
        if len({link.id.casefold() for link in self.links}) != len(self.links):
            raise ValueError("Digital peer link IDs must be unique")
        return self
